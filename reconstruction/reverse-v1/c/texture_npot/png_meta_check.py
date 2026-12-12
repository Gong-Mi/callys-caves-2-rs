"""Pinned ARM32 getTextureInfo: normal and synthetic libpng outcomes."""
import io,json,struct,subprocess,tempfile
from pathlib import Path
import unicorn as u
from unicorn import arm_const as a
from elftools.elf.elffile import ELFFile
from texture_info_check import pinned
from route_check import require
from check import BASE,sha,STOP,STACK,OBJ

SITES={0x189980:'sig',0x1899a8:'reader',0x1899b8:'info_new',0x1899cc:'info_new',
       0x1899f0:'jump_buf',0x1899f4:'jump_status',0x189a0c:'destroy',0x189b04:'destroy',
       0x189b18:'destroy',0x189a48:'diagnostic',0x189a60:'diagnostic',0x189a94:'install',
       0x189aa0:'consumed',0x189aac:'read_header',0x189adc:'ihdr'}
STUB={0x800000+i*4:k for i,k in enumerate(sorted(set(SITES.values())))}
DATA=OBJ+256

def compile_c(tmp,entry,sources,defs,opt,mutant=None):
    inputs=[]
    for name in sources:
        path=BASE/name
        if mutant and mutant[0]==name:
            text=path.read_text();require(text.count(mutant[1])==1,'anchor drift')
            path=tmp/name;path.write_text(text.replace(mutant[1],mutant[2]))
        inputs.append(str(path))
    out=tmp/'model'
    subprocess.run(['clang','--target=armv7a-none-eabi','-mcpu=cortex-a15','-marm','-mfloat-abi=softfp',opt,
        '-ffreestanding','-fno-vectorize','-fno-slp-vectorize','-nostdlib','-I',str(BASE),'-Wl,-Ttext=0x900000',
        '-Wl,-e,'+entry,*[f'-Wl,--defsym={n}={v:#x}' for n,v in defs.items()],*inputs,'-o',str(out)],check=True,timeout=30)
    return out.read_bytes()


def emulator(data,extra=()):
    elf=ELFFile(io.BytesIO(data));vm=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    vm.ctl_set_cpu_model(a.UC_CPU_ARM_CORTEX_A15)
    vm.reg_write(a.UC_ARM_REG_C1_C0_2,0xf00000);vm.reg_write(a.UC_ARM_REG_FPEXC,0x40000000)
    mapped=set()
    def reserve(va,n):
        for page in range(va&~4095,va+n,4096):
            if page not in mapped:
                vm.mem_map(page,4096);mapped.add(page)
    for seg in elf.iter_segments():
        if seg['p_type']=='PT_LOAD':
            reserve(seg['p_vaddr'],seg['p_memsz']);vm.mem_write(seg['p_vaddr'],seg.data())
    for addr in [STOP,STACK,OBJ,0x800000,*extra]:reserve(addr,8)
    return vm,elf['e_entry']


def arm_word(data,va):return struct.unpack_from('<I',data,va)[0]


def machine(data,original,callback):
    vm,entry=emulator(data)
    sites=SITES if original else STUB
    def put(p,*vals):vm.mem_write(p,struct.pack('<%dI'%len(vals),*vals))
    def get(p):return struct.unpack('<I',vm.mem_read(p,4))[0]
    if original:
        put(0x3eb70c,OBJ+512);put(OBJ+512,OBJ+544);put(0x3f0104,0x801000)
    events=[]
    def observe(cpu,pc,size,ctx):
        name=sites[pc];sp=cpu.reg_read(a.UC_ARM_REG_SP)
        v=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]+[get(sp+4*i) for i in range(5)]
        k=sum(e[0]=='info_new' for e in events)
        rv=0;args=[]
        if name=='sig': args=v[:3];rv=int(mode=='signature')
        elif name=='reader':
            args=[bytes(cpu.mem_read(v[0],24)).split(b'\0')[0].decode(),*v[1:4]]
            rv=0 if mode=='reader' else 101
        elif name=='info_new':
            args=v[:1]; rv=0 if mode==('end' if k else 'info') else 102+k
        elif name=='jump_buf':args=v[:3];rv=104
        elif name=='jump_status':args=v[:1];rv=int(mode=='jump')
        elif name=='destroy':args=[get(p) if p else None for p in v[:3]]
        elif name=='diagnostic':
            text=v[1] if original else v[0]
            args=[bytes(cpu.mem_read(text,64)).split(b'\0')[0].decode()]
        elif name=='install':args=[v[0],get(v[1]),get(v[1]+4),v[2]]
        elif name in ('consumed','read_header'): args=v[:2]
        elif name=='ihdr':
            args=v[:2]+[bool(p) for p in v[2:6]]+v[6:9]
            for ptr,val in zip(v[2:6],[w,h,8,6]):put(ptr,val)
            rv=1
        events.append((name,args))
        cpu.reg_write(a.UC_ARM_REG_R0,rv)
        cpu.reg_write(a.UC_ARM_REG_PC,pc+4 if original else cpu.reg_read(a.UC_ARM_REG_LR))
    for pc in sites:vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc)
    mode='';w=h=0
    def run(case):
        nonlocal mode,w,h
        mode,w,h=case;events.clear()
        vm.mem_write(OBJ,b'\xa5'*56);put(OBJ+44,DATA,4096)
        vm.reg_write(a.UC_ARM_REG_R0,OBJ);vm.reg_write(a.UC_ARM_REG_LR,STOP);vm.reg_write(a.UC_ARM_REG_SP,STACK)
        vm.emu_start(0x189968 if original else entry,STOP,count=512)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return list(events),bytes(vm.mem_read(OBJ,56)).hex()
    return run


def main():
    so=pinned();callback=(0x189a88+arm_word(so,0x189b38))&0xffffffff
    defs={name:pc for pc,name in STUB.items()};defs.update(jump_out=0x801000,read_bytes=callback)
    cases=[('success',w,h) for w,h in [(1024,1024),(2048,2048),(1024,2048),(128,256),(13,7)]]
    cases.extend((name,13,7) for name in ('signature','reader','info','end','jump'))
    original=machine(so,True,callback);ref=[original(c) for c in cases]
    for (mode,w,h),(events,obj) in zip(cases,ref):
        destroys=[v for n,v in events if n=='destroy']
        require(destroys=={'info':[[101,None,None]],'end':[[101,102,None]],'jump':[[101,102,103]]}.get(mode,[]),'cleanup')
        require(sum(n=='diagnostic' for n,v in events)==(0 if mode=='success' else 2 if mode=='signature' else 1),'logging')
        want=[6,w,h] if mode=='success' else [0xa5a5a5a5]*3
        require(list(struct.unpack_from('<3I',bytes.fromhex(obj)))==want,'metadata')
    controls={}
    with tempfile.TemporaryDirectory() as td:
        def run(opt,mutant=None):
            data=compile_c(Path(td),'get_texture_info',['png_meta.c'],defs,opt,mutant)
            fn=machine(data,False,callback);return [fn(c) for c in cases]
        for opt in ['-O0','-O2']:
            out=run(opt)
            for v,x,y in zip(cases,ref,out):require(x==y,(opt,v,x,y))
        for name,old,new in [('cursor','t->encoded+8','t->encoded+4'),('cleanup','destroy(&png,&info,0);','destroy(&png,0,0);')]:
            out=run('-O2',('png_meta.c',old,new));controls[name]=sum(x!=y for x,y in zip(ref,out));require(controls[name],name)
    print(json.dumps(dict(so=sha(so),cases=len(cases),trace=sha(json.dumps(ref).encode()),controls=controls,normal=ref[0][0],scope='ARMv7 synthetic libpng and jump status; not an unwind test')))


if __name__=='__main__':main()
