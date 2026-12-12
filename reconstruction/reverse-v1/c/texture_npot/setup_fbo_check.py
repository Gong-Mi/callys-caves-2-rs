"""ARMv7 FBO setup + original debug bind: controlled GL dispatch, not a GPU."""
import itertools,json,struct,tempfile
from pathlib import Path
import unicorn as u
from unicorn import arm_const as a
from check import OBJ,STACK,STOP,BASE,sha
from route_check import require
from texture_info_check import pinned
from png_meta_check import compile_c,emulator
from fbo_bindings import resolve

ARITY=dict(BindTexture=2,TexParameterf=3,GenFramebuffers=2,BindFramebuffer=2,
    FramebufferTexture2D=5,GenRenderbuffers=2,BindRenderbuffer=2,RenderbufferStorage=4,
    FramebufferRenderbuffer=4,Viewport=4,Scissor=4,ClearColor=4,ClearDepthf=1,
    Disable=1,Clear=1,Enable=1,CheckFramebufferStatus=1)
CAPS=['g_SupportPackedDepthStencil','g_SupportDepthStencilAttachment',
      'g_Support24bitDepth','g_SupportSeparate8bitStencil']
CASES: list[tuple]=list(itertools.product((0,1,2),range(16),(0x8cd5,0x8cd6),(7,0xffffffff)))
CASES.extend([(1,0,0x8cd5,7,'null'),(0,0,0x8cd5,7,'invalid'),(1,3,0x8cd5,7,'flip')])
LOG=0x800800


def machine(data,orig,defs):
    vm,entry=emulator(data,[*defs.values(),LOG,OBJ+0x400]);events=[]
    def put(p,*vals):vm.mem_write(p,struct.pack('<%dI'%len(vals),*vals))
    def get(p):return struct.unpack('<I',vm.mem_read(p,4))[0]
    def text(p):return bytes(vm.mem_read(p,128)).split(b'\0')[0].decode() if p else None
    def debug():return (text(get(defs['g_DBG_context'])),get(defs['g_DBG_context']+4))
    def texture():return bytes(vm.mem_read(OBJ,56)).hex()
    status=0;flip=False
    def observe(cpu,pc,size,name):
        regs=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]
        regs.append(get(cpu.reg_read(a.UC_ARM_REG_SP)))
        rv=0
        if name=='log':
            if orig:regs=regs[1:]
            msg=text(regs[0]);args=[msg,regs[1]]
            if not msg: raise ValueError('empty diagnostic')
            if msg.startswith('File:'):args=[msg,text(regs[1]),regs[2]]
            if msg.startswith('CreateTexture'):args.append(regs[2])
        else:
            fn=name.removesuffix('OES');args=regs[:ARITY[fn]]
            if fn.startswith('Gen'):
                target=args[1];require(target in (OBJ+24,OBJ+28,OBJ+32),'output address')
                put(target,{24:41,28:42,32:43}[target-OBJ])
            if fn=='CheckFramebufferStatus':rv=status
            if flip and fn=='FramebufferTexture2D':put(defs['g_UsingGL2'],0)
        events.append((name,args,debug(),texture()))
        cpu.reg_write(a.UC_ARM_REG_R0,rv);cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for i,(name,addr) in enumerate(sorted(defs.items())):
        if name.startswith('FuncPtr_gl'):
            pc=0x800000+4*i;put(addr,pc)
            vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc,user_data=name[len('FuncPtr_gl'):])
    vm.hook_add(u.UC_HOOK_CODE,observe,begin=LOG,end=LOG,user_data='log')
    if orig:
        put(defs['dbg_csol'],OBJ+256);put(OBJ+256,OBJ+512);put(OBJ+524,LOG)
    def run(case):
        nonlocal status,flip
        backend,mask,status,current,*extra=case;flip=extra==['flip']
        events.clear();put(defs['g_UsingGL2'],backend);put(defs['g_CurrentFrameBuffer'],current)
        put(defs['g_DBG_context'],0,0)
        for i,key in enumerate(CAPS):vm.mem_write(defs[key],bytes([(mask>>i)&1]))
        for k,val in zip('xywh',[3,5,127,61]):put(defs['old_view_port_'+k],val)
        put(OBJ,6,37,19,1,4,0xffffffff if extra==['invalid'] else 73,0xffffffff,0xffffffff,0xffffffff,0,0,0,0,0)
        for j,v in enumerate((0 if extra==['null'] else OBJ,37,19)):vm.reg_write(a.UC_ARM_REG_R0+j,v)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(0x1814a0 if orig else entry,STOP,count=3000)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return [list(events),texture(),debug()]
    return run


def main():
    so=pinned();pool=resolve(so)
    defs={name:addr for addr,name in pool.values() if name.startswith(('FuncPtr_gl','g_','old_view_port_','dbg_csol'))}
    defs['fbo_log']=LOG
    original=machine(so,True,defs);ref=[original(c) for c in CASES]
    for c,(events,_,dbg) in zip(CASES,ref):
        backend,mask,status,current,*extra=c
        if extra in (['null'],['invalid']):require(not events,'early exit');continue
        seq=[(n.removesuffix('OES'),args) for n,args,*_ in events]
        require(seq[-1]==('BindFramebuffer',[0x8d40,current]),'restore')
        require([args for n,args in seq if n=='Viewport']==[[0,0,37,19],[3,5,127,61]],'viewport')
        require([args for n,args in seq if n=='Scissor']==[[0,0,37,19],[3,5,127,61]],'scissor')
        attachments=[args[1] for n,args in seq if n=='FramebufferRenderbuffer']
        expected=([0x821a] if mask&2 else [0x8d00,0x8d20]) if mask&1 else ([0x8d00,0x8d20] if mask&8 else [0x8d00])
        require(attachments==expected,(c,attachments))
        require(bool([1 for n,args in seq if n=='log' and args[0].startswith('CreateTexture')])==(status!=0x8cd5),'status log')
        require(dbg==(pool[0x1b38][1],0x48b),'debug context')
    builds={};controls={}
    with tempfile.TemporaryDirectory() as td:
        def run(opt,mutation=None):
            data=compile_c(Path(td),'setup_fbo',['setup_fbo.c'],defs,opt,mutation)
            fn=machine(data,False,defs)
            return [fn(c) for c in CASES],sha(data)
        for opt in ('-O0','-O2'):
            out,builds[opt]=run(opt)
            for c,x,y in zip(CASES,ref,out,strict=True):
                if x!=y:
                    first=next(((l[:3],r[:3]) for l,r in zip(x[0],y[0]) if l!=r),None)
                    raise ValueError((opt,c,first,len(x[0]),len(y[0]),x[2],y[2]))
        for key,old,new in [('backend','g_UsingGL2==1','g_UsingGL2!=0'),('depth','0x81a6','0x81a5'),
                            ('restore','dbg_bind_framebuffer(g_CurrentFrameBuffer)','dbg_bind_framebuffer(0)'),
                            ('wrap','0x2803,33071.0f','0x2803,33024.0f')]:
            bad,_=run('-O2',('setup_fbo.c',old,new))
            controls[key]=sum(x!=y for x,y in zip(ref,bad,strict=True));require(controls[key],key)
    print(json.dumps(dict(so=sha(so),cases=len(ref),builds=builds,trace=sha(json.dumps(ref).encode()),controls=controls,
        sources={n:sha((BASE/n).read_bytes()) for n in ['setup_fbo.c','setup_fbo.h','fbo_bindings.py','setup_fbo_check.py','graphics_create.h','file_create.h']},
        scope='ARMv7 synthetic GL events and return statuses, no driver or GPU.')))


if __name__=='__main__':main()
