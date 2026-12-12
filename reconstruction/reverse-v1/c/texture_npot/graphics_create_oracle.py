"""ARMv7 Graphics::CreateTexture, standalone and with real GR empty-slot path."""
import io,itertools,json,struct,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import BASE,OBJ,STACK,STOP,sha
from png_meta_check import compile_c,emulator,arm_word
from texture_info_check import pinned,head_address
from route_check import require
from cross import region
from alloc_slot_check import NUM,TABLE,ALLOC,RESIZE
from create_empty_check import DEPTH,EMPTY,CREATE,check_image

TEX=OBJ+256
PREV=OBJ+512
BUFFER=OBJ+768
SLOTS=OBJ+1024
SLOT=OBJ+1280
EXTERNAL=dict(texture_alloc=0x27c524,invalidate=0x182598,pixel_alloc=0x27ce78,setup_fbo=0x1814a0)
GL={'gen':0x800100,'bind2d':0x800104,'upload':0x800108}
DIMS=[(0,0),(0,7),(13,0),(13,7),(64,32),(513,257),(1024,2048)]
TAG='jni/../jni/yoyo/../../../Files/Graphics_API/CommonOpenGL/TexturesM.cpp'


def bindings(so):
    check_image(so)
    elf=ELFFile(io.BytesIO(so));tab=elf.get_section_by_name('.dynsym')
    def symbol(name):
        sym,=tab.get_symbol_by_name(name)
        return sym['st_value']
    require(symbol('_ZN8Graphics13CreateTextureEiii13eTextureFlags14eTextureFormat')==CREATE,'entry')
    base=0x1826c4+arm_word(so,0x182888)
    def target(pool):
        slot=(base+arm_word(so,pool))&0xffffffff
        return struct.unpack('<I',region(elf,slot,4))[0]
    defs=dict(EXTERNAL,texture_limit=symbol('MAX_TEXTURE_SIZE'))
    for key,pool,name in [('g_SupportNPOT',0x18288c,'g_SupportNPOT'),('gen',0x182898,'FuncPtr_glGenTextures'),
                          ('bind2d',0x18289c,'FuncPtr_glBindTexture'),('upload',0x1828a0,'FuncPtr_glTexImage2D')]:
        defs[key]=target(pool);require(defs[key]==symbol(name),name)
    defs['texture_list_head']=target(0x182890)
    require(defs['texture_list_head']==head_address(so),'shared texture list')
    return defs


def machine(data,orig,defs,linked):
    vm,start=emulator(data,[*defs.values(),*GL.values(),TABLE,NUM,DEPTH])
    if orig:start=EMPTY if linked else CREATE
    head=defs['texture_list_head']
    def put(p,*words):vm.mem_write(p,struct.pack('<%dI'%len(words),*words))
    def get(p):return struct.unpack('<I',vm.mem_read(p,4))[0]
    def state():return [get(head),*struct.unpack('<14I',vm.mem_read(TEX,56))]
    for name,pc in GL.items():put(defs[name],pc)
    trace=[]
    def observe(cpu,pc,size,name):
        args=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]
        rv=0
        if name=='texture_alloc':args=args[:1];rv=TEX
        elif name=='invalidate':args=[]
        elif name=='pixel_alloc':
            args[1]=bytes(cpu.mem_read(args[1],96)).split(b'\0')[0].decode();rv=BUFFER
        elif name=='gen':args=args[:2];rv=0
        elif name=='bind2d':args=args[:2]
        elif name=='upload':args.extend(struct.unpack('<5I',cpu.mem_read(cpu.reg_read(a.UC_ARM_REG_SP),20)))
        elif name=='setup_fbo':args=args[:3]
        trace.append([name,args,state()])
        if name=='gen':put(args[1],73)
        cpu.reg_write(a.UC_ARM_REG_R0,rv);cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for name,pc in {**EXTERNAL,**GL}.items():vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc,user_data=name)
    def run(case):
        (w,h),support,limit,flags,fmt,fill=case
        trace.clear();put(head,PREV);put(defs['texture_limit'],limit)
        vm.mem_write(defs['g_SupportNPOT'],bytes([support]));vm.mem_write(TEX,bytes([fill])*64)
        if linked:
            put(NUM,1);put(TABLE,1,SLOTS);put(SLOTS,SLOT);vm.mem_write(SLOT,bytes(20))
            vm.mem_write(DEPTH,bytes([int(bool(flags&4))]))
            args=[w,h,int(bool(flags&2)),int(bool(flags&8))]
        else:args=[w,h,3,flags]
        for i,val in enumerate(args):vm.reg_write(a.UC_ARM_REG_R0+i,val)
        put(STACK,fmt);vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(start,STOP,count=4096)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        require(bytes(vm.mem_read(TEX+56,8))==bytes([fill])*8,'guard')
        return [vm.reg_read(a.UC_ARM_REG_R0),state(),list(trace),bytes(vm.mem_read(SLOT,20)).hex() if linked else None]
    return run


def expected(case,linked):
    (w,h),support,limit,flags,fmt,fill=case
    if linked:fmt={1:12,2:13}.get(fmt,6)
    seed=fill*0x01010101
    events=[['texture_alloc',[56],[PREV]+[seed]*14]]
    if not w or not h:
        return [TEX,[TEX,fmt,0,0,0,0,0,0,0,seed,0,0,0,0,PREV],events,None]
    x,y=[n if support else min(limit,1<<(n-1).bit_length()) for n in (w,h)]
    t=[TEX,fmt,x,y,1 if linked else 3,0]+[0xffffffff]*4+[0]*4+[PREV]
    def record(name,*args):events.append([name,list(args),t.copy()])
    record('invalidate')
    if flags&2:
        record('gen',1,TEX+20);t[6]=73
        record('bind2d',0xde1,73)
        record('upload',0xde1,0,0x1908,x,y,0,0x1908,0x1401,0)
        if x.bit_count()!=1 or y.bit_count()!=1:t[5]=4
        record('setup_fbo',TEX,x,y)
    else:
        record('pixel_alloc',4*(x*y+4),TAG,0x506,0);t[10]=t[11]=BUFFER
    slot=struct.pack('<IHHffB3x',TEX,w,h,1/x,1/y,1).hex() if linked else None
    return [0 if linked else TEX,t,events,slot]


def main():
    so=pinned();summary={};controls={}
    with tempfile.TemporaryDirectory() as td:
        for linked in (False,True):
            defs=bindings(so);sources=['graphics_create.c','size.c','npot.c'];entry='Graphics_CreateTexture'
            if linked:
                sources+=['alloc_slot.c','create_empty.c'];entry='create_empty'
                defs.update(gr_table=TABLE,tex_numb=NUM,g_createsurfacedepthbuffers=DEPTH,allocate_slot=ALLOC,resize_slots=RESIZE)
            cases=list(itertools.product(DIMS[3:] if linked else DIMS,[0,1],[1000,2048],
                                         [0,2,6,10,14],[1,2,4] if linked else [6,12,13],[0,0xa5]))
            def test(opt,mutation=None):
                data=so if opt=='original' else compile_c(Path(td),entry,sources,defs,opt,mutation)
                fn=machine(data,opt=='original',defs,linked)
                return [fn(c) for c in cases],sha(data)
            ref=[expected(c,linked) for c in cases];builds={}
            for opt in ('original','-O0','-O2'):
                out,builds[opt]=test(opt)
                for case,x,y in zip(cases,ref,out,strict=True):require(x==y,(opt,case,x,y))
            summary[entry]=dict(cases=len(ref),builds=builds,stream=sha(json.dumps(ref).encode()))
            if not linked:
                for name,old,new in [('branch','!(flags&2)','(flags&2)'),('padding','*h+4u','*h+0u'),
                                     ('flags','t->field28=t->encoded=t->byte_size=t->flags=0;','t->field28=t->encoded=t->byte_size=0; t->flags=flags;'),
                                     ('zero','t->handles[2]=','t->handles[3]=t->handles[2]=')]:
                    bad,_=test('-O2',('graphics_create.c',old,new))
                    controls[name]=sum(x!=y for x,y in zip(bad,ref,strict=True));require(controls[name],name)
    print(json.dumps(dict(so=sha(so),summary=summary,controls=controls,
        scope='ARMv7; real sizing, NPOT marking, optional GR slot scan; controlled memory, GL and FBO interfaces.')))


if __name__=='__main__':main()
