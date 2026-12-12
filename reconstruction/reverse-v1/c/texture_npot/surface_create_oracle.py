"""ARMv7 surface creation and same-instance resize. External texture provider only."""
import io,itertools,json,struct,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import BASE,sha,OBJ,STACK,STOP
from route_check import require
from texture_info_check import pinned
from png_meta_check import emulator,compile_c,arm_word
from surface_get_check import resolve
from gr_free_check import globals_for,EXT,NUM,TABLE
from cross import region

ENTRY={'surface_create':0x170f98,'surface_resize':0x171b68,'surface_exists':0x1714c0,
       'surface_get_width':0x1714d4,'surface_get_height':0x171518,'surface_get_texture':0x17155c}
PROVIDERS=dict(new_surface=0x27c524,new_node=0x27ce78,create_empty=0x173a24,
               delete_surface=0x27d1d0,delete_node=0x27c2d0)
PROVIDERS.update({n:v for n,v in EXT.items() if n!='surface_get'})
UNITS=['surface_create.c','surface_get.c','surface_resize.c','surface_dims.c','gr_free.c']
BUCKET,NODE,VALUE,SLOTS,SLOT,TEX=[OBJ+256*i for i in range(1,7)]
NONE=0xffffffff


def bindings(so):
    elf=ELFFile(io.BytesIO(so)); g=globals_for(so)
    sym,=elf.get_section_by_name('.dynsym').get_symbol_by_name('_Z17GR_Surface_Createiii')
    require((sym['st_value'],sym['st_size'])==(ENTRY['surface_create'],656),'body')
    def relative(pc,pool):return (pc+8+arm_word(so,pool))&NONE
    cursor=relative(0x171084,0x171218)
    require(cursor==relative(0x171088,0x17121c)==relative(0x1710c4,0x171220),'ID cursor')
    base=relative(0x170fb0,0x171204)
    values=[]
    for pool in range(0x171208,0x171218,4):
        values.append(struct.unpack('<I',region(elf,(base+arm_word(so,pool))&NONE,4))[0])
    require(values==[resolve(so),g['current_index'],g['flag_a'],g['flag_b']],'global identities')
    return dict(PROVIDERS,tex_numb=NUM,gr_table=TABLE,currenttargets=g['targets'],next_surface=cursor,
                g_surfaces=values[0],g_ApplicationSurface=values[1],g_ApplicationWidth=values[2],g_ApplicationHeight=values[3])


def machine(data,original,defs):
    vm,_=emulator(data,defs.values());entries=ENTRY
    if not original:
        tab=ELFFile(io.BytesIO(data)).get_section_by_name('.symtab')
        entries={n:tab.get_symbol_by_name(n)[0]['st_value'] for n in ENTRY}
    def put(p,*v):vm.mem_write(p,struct.pack('<%dI'%len(v),*[x&NONE for x in v]))
    def word(p):return struct.unpack('<I',vm.mem_read(p,4))[0]
    def blob(p,n):return bytes(vm.mem_read(p,n)).hex()
    def call(name,*args):
        for i,v in enumerate(args):vm.reg_write(a.UC_ARM_REG_R0+i,v&NONE)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(entries[name],STOP,count=2048)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return vm.reg_read(a.UC_ARM_REG_R0)
    m=defs['g_surfaces'];counter=defs['next_surface'];app=defs['g_ApplicationSurface']
    aw=defs['g_ApplicationWidth'];ah=defs['g_ApplicationHeight']
    def snapshot():
        return [word(counter),word(m+8),word(aw),word(ah),blob(BUCKET,64),blob(NODE,128),blob(VALUE,128),blob(SLOT,20)]
    events=[];handle=0
    def observe(cpu,pc,size,name):
        args=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)];rv=0
        if name=='new_surface':args=args[:1];rv=VALUE+96
        elif name=='new_node':
            args[1]=bytes(cpu.mem_read(args[1],96)).split(b'\0')[0].decode();rv=NODE+96
        elif name=='create_empty':args.append(word(cpu.reg_read(a.UC_ARM_REG_SP)));rv=handle
        elif name in ('Graphics_Flush','reset_target'):args=[]
        else:args=args[:1]
        events.append((name,args,snapshot()))
        cpu.reg_write(a.UC_ARM_REG_R0,rv&NONE)
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for n,pc in PROVIDERS.items():vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc,user_data=n)
    def run(case):
        nonlocal handle
        kind,ids,key,seed,selected,handle=case
        events.clear();vm.mem_write(BUCKET,bytes(64));vm.mem_write(NODE,b'\xa5'*128);vm.mem_write(VALUE,b'\xa5'*128)
        put(m,BUCKET,7,len(ids));put(counter,seed);put(app,selected);put(aw,701);put(ah,709)
        put(defs['currenttargets'],90,91,92,93);put(NUM,1);put(TABLE,1,SLOTS);put(SLOTS,SLOT);put(SLOT,TEX,0,0,0,1)
        for i,ident in enumerate(ids):
            node=NODE+i*32;value=VALUE+i*32;bucket=BUCKET+8*(ident&7);tail=word(bucket+4)
            put(value,ident,0,23,29);put(node,tail,0,ident,value)
            if tail:put(tail+4,node)
            else:put(bucket,node)
            put(bucket+4,node)
        target=key
        if key<0:
            target=seed
            while target in ids:target+=1
        rv=call('surface_create',13,7,key) if kind=='create' else call('surface_resize',key,13,7)
        visible=[[k]+[call(n,k) for n in list(ENTRY)[2:]] for k in sorted(set(ids)|{target})]
        return [rv,list(events),snapshot(),visible]
    return run


def main():
    so=pinned();defs=bindings(so);cases=[]
    for ids,key,seed in [((),-1,1),((1,9,17),-1,25),((1,2,3),-1,1),((9,),-1,1),
                         ((1,9,17),1,23),((1,9,17),9,23),((1,9,17),17,23),((1,9,17),25,23),((1,),1,23), ((),17,23)]:
        target=key if key>=0 else seed
        while key<0 and target in ids:target+=1
        for app,handle in itertools.product((target,99),(-1,0,5)):
            cases.append(('create',ids,key,seed,app,handle))
            if key>=0:cases.append(('resize',ids,key,seed,app,handle))
    fn=machine(so,True,defs);ref=[fn(c) for c in cases]
    for case,(rv,events,snap,visible) in zip(cases,ref):
        kind,ids,key,seed,app,handle=case
        target=key if key>=0 else seed
        while key<0 and target in ids:target+=1
        attempted=key<0 or key in ids;ok=attempted and handle>=0
        want=(target if ok else NONE) if kind=='create' else int(ok)
        require(rv==want,(case,rv,want))
        require(snap[0]==(target+1 if key<0 else seed),'counter')
        require(snap[1]==len(set(ids)-{target})+int(ok),'map count')
        require(snap[2:4]==(([13,7] if ok else [1,1]) if app==target and attempted else [701,709]),'app dimensions')
        ids_out=[row[0] for row in visible if row[1]]
        require(ids_out==sorted((set(ids)-{target})|({target} if ok else set())),'retained map')
        for k,exists,w,h,tex in visible:
            if k!=target: require((w,h,tex)==(23,29,0),'collision neighbor')
            elif ok: require((w,h,tex)==(13,7,handle),'created dimensions')
            else:require(tex==NONE,'removed handle')
        names=[e[0] for e in events]
        expected=['Graphics_Flush'] if kind=='resize' else []
        if kind=='resize' and attempted:expected.append('FreeTexture')
        if key<0:expected+=['new_surface','new_node']
        if attempted:expected.append('create_empty')
        if attempted and not ok:expected+=['delete_surface','delete_node']
        require(names==expected,(case,names))
        for name,args,_ in events:
            if name=='create_empty':require(args==[13,7,1,0,4],args)
    builds={};controls={}
    with tempfile.TemporaryDirectory() as td:
        def build(opt,mutation=None):
            data=compile_c(Path(td),'surface_create',UNITS,defs,opt,mutation)
            run=machine(data,False,defs)
            return [run(c) for c in cases],sha(data)
        for opt in ('-O0','-O2'):
            out,builds[opt]=build(opt)
            for case,want,got in zip(cases,ref,out,strict=True):
                if want!=got:
                    raise ValueError((case,[(e[0],e[1]) for e in want[1]],[(e[0],e[1]) for e in got[1]],want[2][:4],got[2][:4],want[3],got[3]))
        for name,old,new in [('zero','handle>=0','handle>0'),('count','--g_surfaces.count;','(void)g_surfaces.count;'),('height','s->word12=height;','s->word12=width;')]:
            out,_=build('-O2',('surface_create.c',old,new))
            controls[name]=sum(x!=y for x,y in zip(out,ref,strict=True));require(controls[name],name)
    witnesses=[dict(app=c[4],create_result=c[5],returned=row[0],calls=[e[0] for e in row[1]],visible=row[3])
               for c,row in zip(cases,ref,strict=True) if c[0]=='resize' and c[1]==(1,9,17) and c[2]==9]
    print(json.dumps(dict(so=sha(so),witnesses=witnesses,cases=len(cases),resize=sum(c[0]=='resize' for c in cases),builds=builds,controls=controls,
        trace=sha(json.dumps(ref).encode()),cursor=hex(defs['next_surface']),sources={n:sha((BASE/n).read_bytes()) for n in UNITS+['surface_get.h','surface_create_oracle.py']},
        scope='ARMv7 valid synthetic maps, controlled allocation, texture create/free, flush and reset boundaries; no GPU.')))


if __name__=='__main__':main()
