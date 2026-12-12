"""Pinned ARMv7 metadata dispatch and linked file creation. Synthetic headers."""
import io,itertools,json,struct,subprocess,sys,tempfile,zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import APK,BASE,sha,OBJ,STACK,STOP
from route_check import require

SO_SHA='3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a'
FILE=OBJ+512
INFO=OBJ+256
PNG,RAW,PVR=0x474e5089,0x20574152,0x21525650
ALLOC,DISPATCH,HELPER=0x27c524,0x182e7c,0x189968


def pinned():
    if len(sys.argv)==2:
        raw=Path(sys.argv[1]).read_bytes()
        if raw.startswith(b'PK'):
            require(sha(raw)==APK,'APK identity')
            with zipfile.ZipFile(io.BytesIO(raw)) as z: raw=z.read('lib/armeabi-v7a/libyoyo.so')
    elif len(sys.argv)==1:
        raw=(Path.home()/'cally-oracle/libyoyo.so').read_bytes()
    else:
        raise ValueError('expected optional APK or ARMv7 ELF')
    require(sha(raw)==SO_SHA,'ARMv7 ELF identity')
    return raw


def head_address(data):
    from cross import region
    elf=ELFFile(io.BytesIO(data))
    slot=0x182f70+struct.unpack_from('<I',data,0x182ffc)[0]
    return struct.unpack('<I',region(elf,slot,4))[0]


def build(tmp,opt,mode,head,mutant=None):
    defs=dict(texture_alloc=ALLOC,texture_list_head=head,get_texture_info=HELPER)
    if mode=='creator': defs['set_texture_info']=DISPATCH
    entry='set_texture_info' if mode=='info' else 'CreateTextureFromFile'
    files={'info':['texture_info.c'],'creator':['file_create.c'],'linked':['file_create.c','texture_info.c']}[mode]
    sources=[]
    for name in files:
        path=BASE/name
        if mutant and name==mutant[0]:
            text=path.read_text();require(text.count(mutant[1])==1,'mutant anchor')
            path=tmp/name;path.write_text(text.replace(mutant[1],mutant[2]))
        sources.append(str(path))
    out=tmp/'model'
    subprocess.run(['clang','--target=armv7a-none-eabi','-marm',opt,'-nostdlib','-ffreestanding',
                    '-fno-vectorize','-fno-slp-vectorize','-fno-strict-aliasing','-I',str(BASE),
                    '-Wl,-Ttext=0x900000','-Wl,-e,'+entry,
                    *[f'-Wl,--defsym={k}={v:#x}' for k,v in defs.items()],*sources,'-o',str(out)],check=True)
    return out.read_bytes()


def machine(data,original,mode,head):
    elf=ELFFile(io.BytesIO(data));vm=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    mapped=set()
    def reserve(va,size):
        for p in range(va&~4095,va+size,4096):
            if p not in mapped: vm.mem_map(p,4096);mapped.add(p)
    for seg in elf.iter_segments():
        if seg['p_type']=='PT_LOAD':
            reserve(seg['p_vaddr'],seg['p_memsz']);vm.mem_write(seg['p_vaddr'],seg.data())
    for addr in [OBJ,STACK,STOP,head,ALLOC,DISPATCH,HELPER]: reserve(addr,4)
    def words(p,n):return list(struct.unpack('<%dI'%n,vm.mem_read(p,n*4)))
    def put(p,*v):vm.mem_write(p,struct.pack('<%dI'%len(v),*v))
    events=[]
    def observe(cpu,pc,size,ctx):
        r=cpu.reg_read(a.UC_ARM_REG_R0)
        events.append([pc,r,words(head,1)[0],words(OBJ,14)])
        if pc!=ALLOC:
            require(r==OBJ,'header receiver')
            put(OBJ,final,37,19)
        cpu.reg_write(a.UC_ARM_REG_R0,OBJ if pc==ALLOC else 0x9876)
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for pc in ([ALLOC,DISPATCH] if mode=='creator' else [ALLOC,HELPER]):
        vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc)
    def call(v):
        nonlocal final
        fmt,flag,prev,final,header=v
        events.clear();put(head,prev);put(FILE,*header);put(STACK,flag)
        put(OBJ,*seed());put(INFO,*([0xa5a5a5a5]*7))
        args=[OBJ] if mode=='info' else [FILE,48,INFO,fmt]
        for i,value in enumerate(args): vm.reg_write(a.UC_ARM_REG_R0+i,value)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        start=(DISPATCH if mode=='info' else 0x182f3c) if original else elf['e_entry']
        vm.emu_start(start,STOP,count=512)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        require(words(FILE,12)==header,'header changed')
        return [words(OBJ,14),words(INFO,7),words(head,1)[0],list(events),
                None if mode=='info' else vm.reg_read(a.UC_ARM_REG_R0)]
    final=0
    return call


def seed():return [0x51515100+i if i!=11 else FILE for i in range(14)]


def vectors(mode):
    headers=[]
    for w,h in [(13,7),(128,256)]:
        for kind,fmt,decoy,tail in [(RAW,1,0,PVR),(RAW,0,1,0),(RAW,2,1,0),
                                   (PNG,1,0,PVR),(0,2,0,PVR),(0,1,PVR,0)]:
            headers.append([kind,w,h,fmt,decoy,decoy,0,0,0,0,0,tail])
    if mode=='info': return list(itertools.product([6],[0],[0],[6,11],headers))
    return list(itertools.product([6,11],[0,1],[0,OBJ+768],[6,11],headers[:1] if mode=='creator' else headers))


def expected(v,mode):
    fmt,flag,prev,final,h=v
    obj=seed();info=[0xa5a5a5a5]*7;events=[];head=prev
    if mode!='info':
        events.append([ALLOC,56,prev,seed()]);head=OBJ
        obj=[fmt,0,0,0,0 if flag else 2]+[0xffffffff]*4+[0,0,FILE,48,prev]
    if mode=='creator' or h[0]==PNG:
        events.append([DISPATCH if mode=='creator' else HELPER,OBJ,head,obj.copy()])
        obj[:3]=[final,37,19]
    elif h[0]==RAW: obj[:3]=[11 if h[3]==1 else 6,h[1],h[2]]
    elif h[11]==PVR: obj[:3]=[6,h[2],h[1]]
    if mode!='info':
        info[:4]=[obj[1],obj[2],32 if obj[0]==6 else 16,0];info[6]=obj[0]
    return [obj,info,head,events,None if mode=='info' else OBJ]


def check(so,mode,mutants):
    head=head_address(so);cases=vectors(mode);ref=[expected(v,mode) for v in cases]
    runs={};controls={}
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        for opt in ['original','-O0','-O2']:
            data=so if opt=='original' else build(tmp,opt,mode,head)
            call=machine(data,opt=='original',mode,head)
            out=[call(v) for v in cases]
            if out!=ref:
                i=next(i for i,x in enumerate(out) if x!=ref[i]);raise ValueError((opt,cases[i],ref[i],out[i]))
            runs[opt]=sha(json.dumps(out).encode())
        for label,mutation in mutants.items():
            call=machine(build(tmp,'-O2',mode,head,mutation),False,mode,head)
            controls[label]=sum(call(v)!=e for v,e in zip(cases,ref))
            require(controls[label],label)
    return dict(mode=mode,so=sha(so),cases=len(cases),runs=runs,controls=controls,
                scope='ARMv7 synthetic headers; allocation and PNG metadata observed, not libpng')


if __name__=='__main__':
    print(json.dumps(check(pinned(),'info',{
        'raw_offset':('texture_info.c','p[3]==1','p[4]==1'),
        'raw_swap':('texture_info.c','t->height=p[2];','t->height=p[1];'),
        'pvr_offset':('texture_info.c','p[11]','p[5]')})))
