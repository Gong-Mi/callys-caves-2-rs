"""ARMv7 combined texture/FBO calls. Only allocation, GL, logging and invalidation are observers."""
import io,itertools,json,struct,subprocess,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import BASE,OBJ,STACK,STOP,sha
from png_meta_check import emulator
from route_check import require
from texture_info_check import pinned
from graphics_create_oracle import bindings,TEX,PREV,BUFFER,EXTERNAL,TAG
from fbo_bindings import resolve
from setup_fbo_check import ARITY,CAPS,LOG

UNITS=['graphics_create.c','size.c','npot.c','setup_fbo.c']
ORIG={'Graphics_CreateTexture':0x18269c,'setup_fbo':0x1814a0,'dbg_bind_framebuffer':0x1805b4}
CASES=list(itertools.product([0,1],[0,1],[0,1,3,4,8,12],[0x8cd5,0x8cd6],[2,0]))
ARITIES=dict(ARITY,GenTextures=2,TexImage2D=9)


def build(tmp,defs,opt,mutant=None):
    require(not set(ORIG).intersection(defs),'internal symbol overridden')
    out=tmp/'guest'
    sources=[BASE/n for n in UNITS]
    if mutant:
        unit,before,after=mutant
        text=(BASE/unit).read_text();require(text.count(before)==1,'mutation anchor')
        sources[UNITS.index(unit)]=tmp/unit
        (tmp/unit).write_text(text.replace(before,after))
    # Preserve function boundaries for the entry counters in the optimized leg.
    subprocess.run(['clang','--target=armv7a-none-eabi','-mcpu=cortex-a15','-marm',opt,
        '-mfloat-abi=softfp','-ffreestanding','-fno-inline-functions','-fno-vectorize','-fno-slp-vectorize',
        '-nostdlib','-Wl,-Ttext=0x900000','-Wl,-e,Graphics_CreateTexture',
        *[f'-Wl,--defsym={name}={va:#x}' for name,va in defs.items()],
        '-I',str(BASE),*[str(f) for f in sources],'-o',str(out)],check=True,timeout=30)
    return out.read_bytes()


def machine(data,orig,defs):
    vm,_=emulator(data,[*defs.values(),LOG,OBJ+1024]);events=[]
    entries=ORIG.copy()
    if not orig:
        elf=ELFFile(io.BytesIO(data));tab=elf.get_section_by_name('.symtab')
        for name in ORIG:
            sym,=tab.get_symbol_by_name(name)
            require(isinstance(sym['st_shndx'],int) and sym['st_size']>0 and
                    elf.get_section(sym['st_shndx'])['sh_flags']&4,name)
            entries[name]=sym['st_value']
    require(len(set(entries.values()))==3,'aliased entry')
    def put(p,*vals):vm.mem_write(p,struct.pack('<%dI'%len(vals),*vals))
    def word(p):return struct.unpack('<I',vm.mem_read(p,4))[0]
    def text(p):return bytes(vm.mem_read(p,128)).split(b'\0')[0].decode() if p else ''
    head=defs['texture_list_head'];dbg=defs['g_DBG_context']
    def state():return [word(head),text(word(dbg)),word(dbg+4),*struct.unpack('<14I',vm.mem_read(TEX,56))]
    def record(name,args):events.append((name,args,state()))
    def entered(cpu,pc,size,name):
        n={'Graphics_CreateTexture':4,'setup_fbo':3,'dbg_bind_framebuffer':1}[name]
        record(name,[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(n)])
    for name,pc in entries.items():vm.hook_add(u.UC_HOOK_CODE,entered,begin=pc,end=pc,user_data=name)
    status=0
    def external(cpu,pc,size,name):
        sp=cpu.reg_read(a.UC_ARM_REG_SP)
        regs=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]
        args=regs;rv=0
        if name=='texture_alloc':args=regs[:1];rv=TEX
        elif name=='pixel_alloc':args=[regs[0],text(regs[1]),*regs[2:]];rv=BUFFER
        elif name=='invalidate':args=[]
        elif name=='log':
            if orig:regs=regs[1:]
            msg=text(regs[0]);args=[msg,regs[1]]
            if msg.startswith('CreateTexture'):args.append(regs[2])
        else:
            fn=name.removesuffix('OES');arity=ARITIES[fn]
            args=(regs+[word(sp+4*i) for i in range(max(0,arity-4))])[:arity]
            if fn.startswith('Gen'):
                require(args[0]==1,'generation count')
                put(args[1],{TEX+20:73,TEX+24:41,TEX+28:42,TEX+32:43}[args[1]])
            if fn=='CheckFramebufferStatus':rv=status
        record(name,args)
        cpu.reg_write(a.UC_ARM_REG_R0,rv);cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    hooks={pc:n for n,pc in EXTERNAL.items() if n!='setup_fbo'}
    hooks[LOG]='log'
    gl={addr:name[10:] for name,addr in defs.items() if name.startswith('FuncPtr_gl')}
    gl.update({defs['gen']:'GenTextures',defs['upload']:'TexImage2D',defs['bind2d']:'BindTexture'})
    for i,(addr,name) in enumerate(sorted(gl.items())):
        pc=0x800100+4*i;put(addr,pc);hooks[pc]=name
    require(set(entries.values()).isdisjoint(hooks),'internal hook collision')
    for pc,name in hooks.items():vm.hook_add(u.UC_HOOK_CODE,external,begin=pc,end=pc,user_data=name)
    if orig:
        put(defs['dbg_csol'],OBJ+1024);put(OBJ+1024,OBJ+1088);put(OBJ+1100,LOG)
    def run(case):
        nonlocal status
        npot,gl2,mask,status,flags=case;events.clear()
        vm.mem_write(TEX,b'\xa5'*64);put(head,PREV);put(dbg,0,0)
        put(defs['texture_limit'],2048);put(defs['g_UsingGL2'],gl2);put(defs['g_CurrentFrameBuffer'],7)
        vm.mem_write(defs['g_SupportNPOT'],bytes([npot]))
        for i,name in enumerate(CAPS):vm.mem_write(defs[name],bytes([(mask>>i)&1]))
        for k,v in zip('xywh',[3,5,127,61]):put(defs['old_view_port_'+k],v)
        for j,v in enumerate([37,19,1,flags]):vm.reg_write(a.UC_ARM_REG_R0+j,v)
        put(STACK,6);vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(entries['Graphics_CreateTexture'],STOP,count=12000)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        require(vm.reg_read(a.UC_ARM_REG_R0)==TEX and word(head)==TEX and word(TEX+52)==PREV,'publication')
        require(bytes(vm.mem_read(TEX+56,8))==b'\xa5'*8,'guard')
        w,h=(37,19) if npot else (64,32)
        require((word(TEX+4),word(TEX+8))==(w,h),'actual size')
        names=[n for n,_,_ in events]
        internals=[n for n in names if n in ORIG]
        if flags:
            require(internals==['Graphics_CreateTexture','setup_fbo','dbg_bind_framebuffer','dbg_bind_framebuffer'],internals)
            require([v for n,v,_ in events if n=='setup_fbo']==[[TEX,w,h]],'setup dimensions')
            require([v for n,v,_ in events if n=='dbg_bind_framebuffer']==[[41],[7]],'bind order')
            require([v for n,v,_ in events if n=='TexImage2D']==[[0xde1,0,0x1908,w,h,0,0x1908,0x1401,0]],'storage')
            suffix='' if gl2 else 'OES'
            require(names.count('CheckFramebufferStatus'+suffix)==1 and events[-1][:2]==('BindFramebuffer'+suffix,[0x8d40,7]),'FBO check and restore')
            require([v[1:] for n,v,_ in events if n=='log' and v[0].startswith('CreateTexture')]==([] if status==0x8cd5 else [[status,status]]),'failure log')
            require(word(TEX+16)==(4 if npot else 0),'NPOT bit')
        else:
            require(names==['Graphics_CreateTexture','texture_alloc','invalidate','pixel_alloc'],names)
            require(events[-1][1]==[4*(w*h+4),TAG,0x506,0] and word(TEX+40)==BUFFER,'CPU path')
        return [list(events),state()]
    return run


def main():
    so=pinned();defs=bindings(so);del defs['setup_fbo']
    defs.update({n:v for v,n in resolve(so).values() if n.startswith(('FuncPtr_gl','g_','old_view_port_','dbg_csol'))})
    defs['fbo_log']=LOG
    original=machine(so,True,defs);ref=[original(c) for c in CASES]
    builds={}
    with tempfile.TemporaryDirectory() as td:
        for opt in ('-O0','-O2'):
            data=build(Path(td),defs,opt);builds[opt]=sha(data);fn=machine(data,False,defs)
            for case,want in zip(CASES,ref,strict=True):
                got=fn(case)
                if got!=want:
                    first=next(((x,y) for x,y in zip(want[0],got[0]) if x!=y),None)
                    raise ValueError((opt,case,first,want[1],got[1]))
        controls={}
        for key,unit,old,new,reason in [
            ('requested_size','graphics_create.c','setup_fbo(t,w,h);','setup_fbo(t,width,height);','setup dimensions'),
            ('wrong_restore','setup_fbo.c','dbg_bind_framebuffer(g_CurrentFrameBuffer);','dbg_bind_framebuffer(0);','bind order'),
            ('missing_log','setup_fbo.c','status!=0x8cd5','status==0xdead','failure log')]:
            fn=machine(build(Path(td),defs,'-O2',(unit,old,new)),False,defs)
            rejected=0
            for case,want in zip(CASES,ref,strict=True):
                try: actual=fn(case)
                except ValueError as exc:
                    if str(exc)!=reason:raise
                    rejected+=1
                else:require(actual==want,('unexpected mutation effect',key,case))
            require(rejected>0,key);controls[key]=rejected
    print(json.dumps(dict(so=sha(so),cases=len(ref),builds=builds,controls=controls,trace=sha(json.dumps(ref).encode()),
        cpu=sum(not c[-1] for c in CASES),gpu_path=sum(bool(c[-1]) for c in CASES),
        incomplete=sum(bool(c[-1]) and c[3]!=0x8cd5 for c in CASES),
        sources={n:sha((BASE/n).read_bytes()) for n in UNITS+['graphics_fbo_chain.py','graphics_create.h','setup_fbo.h','file_create.h']},
        scope='ARMv7 real function entries; GL/diagnostics, allocator and invalidation controlled; no GPU.')))


if __name__=='__main__':main()
