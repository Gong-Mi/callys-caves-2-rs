"""ARMv7: test Create_Empty alone, with the slot scan, and after real Resize."""
import io,itertools,json,struct,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import BASE,OBJ,STACK,STOP,sha
from route_check import require
from texture_info_check import pinned
from png_meta_check import compile_c,emulator,arm_word
from surface_create_oracle import bindings as surface_bindings,UNITS
from alloc_slot_check import TABLE,NUM,RESIZE,ALLOC
from cross import region

EMPTY,SCAN,CREATE,RESIZE_ENTRY=0x173a24,0x173944,0x18269c,0x171b68
SLOTS,OLD,NEW,TEX,BUCKET,NODE,SURFACE=[OBJ+256*i for i in range(1,8)]
DEPTH=0x3f2414
PAIRS=[(37,19,64,32),(13,7,13,7),(1024,2048,1024,2048)]
CASES=list(itertools.product(PAIRS,[0,1],[0,1],[0,1],[0,1,2,4],[0,2],[False,True]))
CHAIN=list(itertools.product(PAIRS,[1],[0],[0,1],[4],[0,2],[False,True]))


def check_image(so):
    elf=ELFFile(io.BytesIO(so));tab=elf.get_section_by_name('.dynsym')
    for name,expected in [('_Z23GR_Texture_Create_Emptyiibbi',(EMPTY,252)),
                          ('g_createsurfacedepthbuffers',(DEPTH,1)),('tex_textures',(TABLE,8))]:
        sym,=tab.get_symbol_by_name(name)
        require((sym['st_value'],sym['st_size'])==expected,name)
    for pc,literal,value in [(0x173a5c,0x173b18,DEPTH),(0x173aa8,0x173b1c,TABLE)]:
        slot=(pc+8+arm_word(so,literal))&0xffffffff
        require(struct.unpack('<I',region(elf,slot,4))[0]==value,'global identity')


def machine(data,original,defs,mode):
    vm,entry=emulator(data,[*defs.values(),TABLE,NUM,DEPTH,CREATE,SCAN])
    if original: entry=RESIZE_ENTRY if mode=='resize' else EMPTY
    def put(addr,*words):vm.mem_write(addr,struct.pack('<%dI'%len(words),*words))
    def word(addr):return struct.unpack('<I',vm.mem_read(addr,4))[0]
    events=[];index=tw=th=0;present=False
    def observe(cpu,pc,size,name):
        regs=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]
        ret=0
        if name=='alloc_slot':events.append(['scan']);ret=index
        elif name=='create':
            events.append(['create',*regs,word(cpu.reg_read(a.UC_ARM_REG_SP))])
            # External graphics work may relocate the table. Preserve the old
            # slot as a decoy so a stale lookup is observable in the final dump.
            put(SLOTS+index*4,NEW)
            ret=TEX if present else 0
        elif name=='FreeTexture':events.append(['release',regs[0]])
        elif name=='Graphics_Flush':events.append(['flush'])
        else:raise ValueError(('unexpected provider',name))
        cpu.reg_write(a.UC_ARM_REG_R0,ret)
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    hooks={CREATE:'create'}
    if mode=='unit':hooks[SCAN]='alloc_slot'
    if mode=='resize':
        for label in ('FreeTexture','Graphics_Flush','reset_target'):hooks[defs[label]]=label
    for pc,name in hooks.items():vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc,user_data=name)
    def run(case):
        nonlocal index,present,tw,th
        (w,h,tw,th),option,extra,depth,fmt,index,present=case
        events.clear();put(NUM,3);put(TABLE,3,SLOTS)
        for i in range(3):
            ptr=OLD+32*i;put(SLOTS+4*i,ptr)
            vm.mem_write(ptr,b'\xa5'*32);put(ptr,TEX+64 if i==index and mode=='resize' else 0)
            vm.mem_write(ptr+16,bytes([int(i!=index or mode=='resize')]))
        vm.mem_write(NEW,b'\xa5'*32);put(TEX,6,tw,th)
        vm.mem_write(DEPTH,bytes([depth]))
        if mode=='resize':
            put(defs['g_surfaces'],BUCKET,7,1);put(BUCKET+8,NODE,NODE)
            put(NODE,0,0,17,SURFACE);put(SURFACE,17,index,23,29)
            put(defs['currenttargets'],90,91,92,93);put(defs['g_ApplicationSurface'],17)
            put(defs['g_ApplicationWidth'],23);put(defs['g_ApplicationHeight'],29)
            args=[17,w,h]
        else:args=[w,h,option,extra]
        for j,val in enumerate(args):vm.reg_write(a.UC_ARM_REG_R0+j,val)
        put(STACK,fmt);vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(entry,STOP,count=4096)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        state=[]
        if mode=='resize':
            state=list(struct.unpack('<4I',vm.mem_read(SURFACE,16)))+[word(defs['g_ApplicationWidth']),word(defs['g_ApplicationHeight'])]
        return [vm.reg_read(a.UC_ARM_REG_R0),list(events),bytes(vm.mem_read(NEW,32)).hex(),
                bytes(vm.mem_read(OLD,96)).hex(),state,word(SLOTS+4*index),word(NUM)]
    return run


def expected(case,mode):
    (w,h,tw,th),option,extra,depth,fmt,index,present=case
    flags=(2+8*extra+4*depth) if option else 0
    events={'unit':[['scan']],'scan':[],'resize':[['flush'],['release',TEX+64]]}[mode]
    events.append(['create',w,h,1,flags,{1:12,2:13}.get(fmt,6)])
    slot=struct.pack('<IHHffB',TEX if present else 0,w,h,1/tw if present else 1,1/th if present else 1,1)+b'\xa5'*15
    old=bytearray(b'\xa5'*96)
    for i in range(3):
        struct.pack_into('<I',old,32*i,0);old[32*i+16]=int(i!=index)
    state=[17,index,w,h,w,h] if mode=='resize' else []
    return [1 if state else index,events,slot.hex(),old.hex(),state,NEW,3]


def main():
    so=pinned();check_image(so);summary={};controls={}
    with tempfile.TemporaryDirectory() as td:
        for mode in ('unit','scan','resize'):
            defs=dict(gr_table=TABLE,g_createsurfacedepthbuffers=DEPTH,Graphics_CreateTexture=CREATE)
            files=['create_empty.c'];entry='create_empty'
            if mode=='unit':defs['alloc_slot']=SCAN
            else:
                files.append('alloc_slot.c');defs.update(tex_numb=NUM,resize_slots=RESIZE,allocate_slot=ALLOC)
            if mode=='resize':
                entry='surface_resize';files+=UNITS;defs.update(surface_bindings(so));del defs['create_empty']
            cases=CHAIN if mode=='resize' else CASES
            def arm(opt,mutant=None):
                data=so if opt=='original' else compile_c(Path(td),entry,files,defs,opt,mutant)
                fn=machine(data,opt=='original',defs,mode)
                return [fn(c) for c in cases],sha(data)
            ref=[expected(c,mode) for c in cases];builds={}
            for opt in ('original','-O0','-O2'):
                actual,builds[opt]=arm(opt)
                for c,x,y in zip(cases,ref,actual,strict=True):require(x==y,(mode,opt,c,x,y))
            summary[mode]=dict(cases=len(ref),builds=builds,stream=sha(json.dumps(ref).encode()))
            if mode=='unit':
                for name,old,new in [('inverse','(int32_t)texture->width','width'),('depth','flags|=4','flags|=0'),
                                     ('format','format==2 ? 13','format==2 ? 12'),('null','slot->active=1','slot->active=texture!=0')]:
                    actual,_=arm('-O2',('create_empty.c',old,new))
                    controls[name]=sum(x!=y for x,y in zip(ref,actual,strict=True));require(controls[name],name)
    print(json.dumps(dict(so=sha(so),summary=summary,controls=controls,
        scope='ARMv7 synthetic texture provider, valid free slots and same-instance resize. Null provider return is a control, not runtime reachability.')))


if __name__=='__main__':main()
