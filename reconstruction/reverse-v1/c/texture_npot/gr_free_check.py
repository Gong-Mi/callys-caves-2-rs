"""ARMv7 GR free chain and actual AllocTexture reuse with controlled providers."""
import io,itertools,json,struct,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import arm_const as a
import unicorn as u
from png_meta_check import arm_word,compile_c,emulator
from texture_info_check import pinned
from route_check import require
from cross import region
from check import OBJ,STOP,STACK,BASE,sha
from alloc_slot_check import NUM,TABLE,RESIZE,ALLOC

ENTRIES={'gr_texture_exists':0x173e2c,'gr_texture_free':0x173f84,'free_surface_data':0x171a90,
         'gr_texture_free_only':0x171ae4,'alloc_slot':0x173944}
EXT={'FreeTexture':0x180f98,'Graphics_Flush':0x1852ec,'surface_get':0x170f48,'reset_target':0x171808}
OLD,NEW,SURF,SLOT,ALT,TEX= [OBJ+i*256 for i in range(1,7)]

def globals_for(so):
    elf=ELFFile(io.BytesIO(so))
    def resolve(pc,pool):
        slot=(pc+8+arm_word(so,pool))&0xffffffff
        return struct.unpack('<I',region(elf,slot,4))[0]
    require(resolve(0x173e38,0x173e68)==NUM and resolve(0x173e4c,0x173e6c)==TABLE and
            resolve(0x173f9c,0x173fd8)==TABLE,'texture globals')
    return dict(targets=resolve(0x171aa8,0x171ae0),current_index=resolve(0x171b10,0x171b5c),
                flag_a=resolve(0x171b40,0x171b60),flag_b=resolve(0x171b44,0x171b64))


def machine(data,orig,g):
    vm,_=emulator(data,[NUM,TABLE,0x48ffb0,RESIZE,ALLOC,*EXT.values(),*g.values()])
    entries=dict(ENTRIES,surface_get_width=0x1714d4,surface_get_height=0x171518,
                 surface_get_texture=0x17155c,surface_exists=0x1714c0)
    getter=EXT['surface_get']
    if not orig:
        table=ELFFile(io.BytesIO(data)).get_section_by_name('.symtab')
        getter=table.get_symbol_by_name('surface_get')[0]['st_value']
        entries={name:table.get_symbol_by_name(name)[0]['st_value'] for name in entries}
    def put(p,*v):vm.mem_write(p,struct.pack('<%dI'%len(v),*[i&0xffffffff for i in v]))
    def word(p):return struct.unpack('<I',vm.mem_read(p,4))[0]
    def call(name,index):
        vm.reg_write(a.UC_ARM_REG_R0,index&0xffffffff)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(entries[name],STOP,count=2048)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return vm.reg_read(a.UC_ARM_REG_R0)
    trace=[]
    swap=change=absent=False
    def observe(cpu,pc,size,name):
        arg=cpu.reg_read(a.UC_ARM_REG_R0); ret=0
        if name=='reset_target' and change: put(SURF+4,2)
        if name=='FreeTexture' and swap: put(TABLE+4,NEW)
        trace.append((name,arg if name in ('surface_get','FreeTexture') else None))
        cpu.reg_write(a.UC_ARM_REG_R0,ret);cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for name,pc in EXT.items():
        if name!='surface_get':vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc,user_data=name)
    def visible(key):
        return [call(n,key) for n in ('surface_get_width','surface_get_height','surface_get_texture','surface_exists')]
    vm.hook_add(u.UC_HOOK_CODE,lambda cpu,pc,size,ctx: trace.append(('surface_get',cpu.reg_read(a.UC_ARM_REG_R0))),begin=getter,end=getter)
    def run(case):
        nonlocal swap,change,absent
        kind,index,active,has,match,current,swap,change,absent=case
        trace.clear();put(NUM,3,3,OLD)
        for base in [OLD,NEW]:put(base,SLOT,SLOT+32,SLOT+64)
        put(NEW+4,ALT)
        for i,p in enumerate([SLOT,SLOT+32,SLOT+64,ALT]):
            vm.mem_write(p,b'\x5a'*32);put(p,TEX+i*16 if i!=1 or has else 0)
            vm.mem_write(p+16,bytes([active if i==1 else 1]))
        put(SURF,19,1,23,29,31)
        # Surface 17 shares bucket 1 with key 1, but points to a different texture.
        buckets,node,other=OBJ+1792,OBJ+2048,OBJ+2304
        put(0x48ffb0,buckets,7,0)
        put(buckets+8,node,0)
        put(node,0,0 if absent else node+32,1,other)
        put(node+32,0,0,17,SURF)
        put(other,19,0,23,29,31)
        put(g['targets'],*[index if match in (i,4) else 90+i for i in range(4)])
        put(g['current_index'],index if current else 99)
        put(g['flag_a'],7);put(g['flag_b'],8)
        before=visible(index) if kind=='gr_texture_free_only' else None
        trace.clear()
        result=call(kind,index)
        release_events=list(trace)
        after=visible(index) if before is not None else None
        if kind=='gr_texture_free':result=None
        snapshot=bytes(vm.mem_read(SLOT,96))+bytes(vm.mem_read(ALT,32))
        free=[i for i in range(3) if call('gr_texture_exists',i)==0]
        reuse=call('alloc_slot',0) if free else None
        require(reuse==(min(free) if free else None),'first free')
        return [result,release_events,snapshot.hex(),[word(SURF+4*i) for i in range(5)],
                word(g['flag_a']),word(g['flag_b']),word(NUM),word(TABLE),reuse,before,after]
    return run


def main():
    so=pinned();g=globals_for(so)
    names={s['st_value']:s.name for s in ELFFile(io.BytesIO(so)).get_section_by_name('.dynsym').iter_symbols() if s['st_value'] in g.values()}
    print({k:(hex(v),names.get(v)) for k,v in g.items()})
    cases=[(k,i,b,p,-1,False,s,False,False) for k,i,b,p,s in itertools.product(
        ('gr_texture_exists','gr_texture_free'),(-1,1,3),(0,1,255),(False,True),(False,True))]
    cases += [(k,17,1,True,m,c,False,r,False) for k,m,c,r in itertools.product(
        ('free_surface_data','gr_texture_free_only'),range(-1,5),(False,True),(False,True))]
    cases += [(k,17,1,True,-1,True,False,False,True) for k in ('free_surface_data','gr_texture_free_only')]
    original=machine(so,True,g);ref=[original(c) for c in cases]
    for c,row in zip(cases,ref):
        k,i,b,p,m,current,swap,change,absent=c
        result,trace,raw,surface,fa,fb,num,length,reuse,before,after=row
        if before is not None:
            missing=0xffffffff
            if absent:
                require(before==after==[7,8,missing,0],'absent application')
            else:
                require(before==([7,8,1,1] if current else [23,29,1,1]),'before release')
                require(after==([1,1,missing,1] if current else [0,0,missing,1]),'after release')
        require((num,length)==(3,3),'count changed')
        if k=='gr_texture_exists':require(result==(b if i==1 else 0),'active byte')
        if k=='gr_texture_free' and i==1 and b:
            require(reuse==1,'slot reuse')
            offset=96 if p and swap else 32
            slot=bytes.fromhex(raw)[offset:offset+32]
            require(slot==bytes(4)+b'\x5a'*12+b'\0'+b'\x5a'*15,'retained slot fields')
        if k=='gr_texture_free_only':
            require(result==int(not absent),'free only return')
            require(surface==([19,1,23,29,31] if absent else [19,0xffffffff,0,0,31]),'surface state')
            require((fa,fb)==((1,1) if current and not absent else (7,8)),'flags')
            want=[('Graphics_Flush',None),('surface_get',17)]
            if not absent:
                if m>=0:want.append(('reset_target',None))
                idx=2 if m>=0 and change else 1
                want.append(('FreeTexture',TEX+16*idx));require(reuse==idx,'surface slot reuse')
            require(trace==want,(trace,want))
    require([names[g[k]] for k in ('targets','current_index','flag_a','flag_b')]==
            ['currenttargets','g_ApplicationSurface','g_ApplicationWidth','g_ApplicationHeight'],'global identities')
    defs=dict({names[v]:v for v in g.values()},**EXT,tex_numb=NUM,gr_table=TABLE,resize_slots=RESIZE,allocate_slot=ALLOC)
    del defs['surface_get']
    defs['g_surfaces']=0x48ffb0
    with tempfile.TemporaryDirectory() as td:
        def run(opt,mutant=None):
            data=compile_c(Path(td),'gr_texture_free_only',['gr_free.c','alloc_slot.c','surface_get.c','surface_dims.c'],defs,opt,mutant)
            fn=machine(data,False,g)
            return [fn(c) for c in cases]
        for opt in ('-O0','-O2'):
            out=run(opt)
            for c,x,y in zip(cases,ref,out):require(x==y,(opt,c,x,y))
        controls={}
        for name,old,new in [('stale','slot=gr_table.slots[index];\n        slot->texture','slot=slot;\n        slot->texture'),
                             ('target_count','i<4','i<3'),('width','s->texture_index=-1;','s->texture_index=65535;')]:
            out=run('-O2',('gr_free.c',old,new))
            controls[name]=sum(x!=y for x,y in zip(ref,out));require(controls[name],name)
    print(json.dumps(dict(so=sha(so),cases=len(cases),trace=sha(json.dumps(ref).encode()),controls=controls,
        same_instance=sum(row[-1] is not None for row in ref),
        observations=sorted({tuple(row[-1]) for row in ref if row[-1] is not None}),
        scope='ARMv7 same-instance getters across Free_Only; external graphics calls controlled; no GPU or allocator')))


if __name__=='__main__':main()
