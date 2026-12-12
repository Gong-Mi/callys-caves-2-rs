"""ARMv7 LoadTextureFromPNG: original and compiled C under the same observers."""
import io, itertools, json, struct, subprocess, sys, tempfile, zipfile
from collections import Counter
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import APK, BASE, sha, STACK, STOP, OBJ
from route_check import pages, require

EXTERNAL = {'read_png':0x18a24c,'invalidate':0x182598,'generate':0x181db0,
            'release_png':0x18a518,'log_failure':0x700100}
CELLS = {'texture_scale':'g_TextureScale','gen':'FuncPtr_glGenTextures',
         'bind2d':'FuncPtr_glBindTexture','upload':'FuncPtr_glTexImage2D'}
BUF, PIX, CONSOLE = OBJ+0x100, OBJ+0x200, OBJ+0x300
ID=0x12345678


def symbol(elf,name):
    sym,=elf.get_section_by_name('.dynsym').get_symbol_by_name(name)
    return sym['st_value']


def compile_model(tmp,source,opt,cells):
    out=tmp/'model'
    # ARM32 functions are defined as absolute observer addresses at link time.
    defs=['-Wl,--defsym='+k+'='+hex(v) for k,v in {**cells,**EXTERNAL}.items()]
    subprocess.run(['clang','--target=armv7a-none-eabi','-marm',opt,'-ffreestanding',
                    '-nostdlib','-I',str(BASE),'-Wl,-Ttext=0x900000','-Wl,-e,load_png',
                    *defs,str(source),'-o',str(out)],check=True,timeout=20)
    return out.read_bytes()


def machine(data,cells,original):
    elf=ELFFile(io.BytesIO(data))
    start=symbol(elf,'_Z18LoadTextureFromPNGP7Texture10eMipEnable') if original else elf['e_entry']
    vm=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    mapped=set()
    def reserve(addr,n):
        for page in range(addr & ~4095,addr+n,4096):
            if page not in mapped:
                mapped.add(page)
                vm.mem_map(page,4096)
    for seg in elf.iter_segments():
        if seg['p_type']=='PT_LOAD':
            reserve(seg['p_vaddr'],seg['p_memsz'])
            vm.mem_write(seg['p_vaddr'],seg.data())
    def put(addr,v):
        vm.mem_write(addr,struct.pack('<I',v))
    def get(addr):
        return struct.unpack('<I',vm.mem_read(addr,4))[0]
    for address in [OBJ,STACK,STOP,*cells.values(),*EXTERNAL.values()]:
        reserve(address,4)
    hooks={v:k for k,v in EXTERNAL.items()}
    for i,k in enumerate(('gen','bind2d','upload')):
        target=0x700200+i*4
        put(cells[k],target)
        hooks[target]=k
    if original:
        require(get(cells['texture_scale'])==1,'file scale')
        put(symbol(elf,'dbg_csol'),CONSOLE)
        put(CONSOLE,CONSOLE+16)
        put(CONSOLE+28,EXTERNAL['log_failure'])
    def observe(cpu,pc,size,user):
        name=hooks[pc]
        r=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]
        sp=cpu.reg_read(a.UC_ARM_REG_SP)
        args=r+[get(sp+i*4) for i in range(5)]
        rv=0xdeadbeef
        payload=[]
        snap=struct.unpack('<14I',cpu.mem_read(OBJ,56))
        if name=='read_png':
            payload=[r[0],r[1],args[4]]
            if success:
                put(r[2],width); put(r[3],height)
            rv=PIX if success else 0
        elif name=='invalidate' and perturb:
            put(cells['texture_scale'],factor+1)
        elif name=='gen':
            payload=[r[0]]
            put(r[1],ID)
        elif name=='bind2d':
            payload=r[:2]
        elif name=='upload':
            payload=args[:9]
            if perturb:
                put(OBJ+16,get(OBJ+16)^16)
        elif name=='generate':
            payload=args[:5]
            put(OBJ+16,get(OBJ+16)|32)
        elif name=='log_failure' and original:
            require(r[0]==CONSOLE and bytes(cpu.mem_read(r[1],64)).split(b'\0')[0]==
                    b'LoadTextureFromPNG :: a PNG error occured','diagnostic')
        trace.append((name,payload,snap))
        cpu.reg_write(a.UC_ARM_REG_R0,rv)
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for addr in hooks:
        vm.hook_add(u.UC_HOOK_CODE,observe,begin=addr,end=addr)
    width=height=factor=success=perturb=0
    trace=[]
    def call(case):
        nonlocal width,height,factor,success,perturb
        (width,height),flags,factor,mip,success,perturb=case
        trace.clear()
        put(cells['texture_scale'],factor)
        vm.mem_write(OBJ,struct.pack('<14I',*initial(flags)))
        for reg,value in [(a.UC_ARM_REG_R0,OBJ),(a.UC_ARM_REG_R1,mip&0xffffffff),
                          (a.UC_ARM_REG_SP,STACK),(a.UC_ARM_REG_LR,STOP)]:
            vm.reg_write(reg,value)
        vm.emu_start(start,STOP,count=1024)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return list(trace),struct.unpack('<14I',vm.mem_read(OBJ,56)),vm.reg_read(a.UC_ARM_REG_R0)
    return call


def initial(flags):
    return [11,91,93,99,flags,0xffffffff,66,77,88,99,0,BUF,731,0]


def predict(case):
    (w,h),flags,factor,mip,success,perturb=case
    t=initial(flags)
    trace=[]
    def event(name,*args):
        trace.append((name,list(args),tuple(t)))
    event('read_png',BUF,731,int(not flags&2))
    if not success:
        event('log_failure')
        return trace,tuple(t),0
    event('invalidate')
    t[1:3]=[w*(factor+perturb),h*(factor+perturb)]
    event('gen',1)
    event('bind2d',0xde1,ID)
    event('upload',0xde1,0,0x1908,w,h,0,0x1908,0x1401,PIX)
    t[4]=(flags^(16 if perturb else 0))|64
    if mip==1 or (mip==2 and t[4]&16):
        event('generate',OBJ,w,h,4,PIX)
        t[4]|=32
    event('release_png')
    t[0],t[5]=6,ID
    return trace,tuple(t),ID


def main():
    apk=Path(sys.argv[1]).read_bytes()
    require(sha(apk)==APK,'APK')
    with zipfile.ZipFile(io.BytesIO(apk)) as z:
        so=z.read('lib/armeabi-v7a/libyoyo.so')
        dims=pages(z.read('assets/game.droid'))+[(1,1),(13,7)]
    elf=ELFFile(io.BytesIO(so))
    cells={k:symbol(elf,v) for k,v in CELLS.items()}
    cases=list(itertools.product(dims,[0,2,16,18,32,64,0xff], [1,2],[-1,0,1,2,3],[0,1],[0]))
    cases+=list(itertools.product([(13,7)],[0,16],[1],[2],[1],[1]))
    expected=[predict(c) for c in cases]
    runs={}
    controls={}
    def test(data,label):
        call=machine(data,cells,label=='original')
        results=[]
        for case,want in zip(cases,expected):
            actual=call(case)
            require(actual==want,(label,case,actual,want))
            results.append(actual)
        runs[label]=dict(image=sha(data),stream=sha(json.dumps(results).encode()))
    test(so,'original')
    source=BASE/'png_load.c'
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory)
        for opt in ('-O0','-O2'):
            test(compile_model(tmp,source,opt,cells),opt)
        for tag,old,new in [('scale','0x1908,width,height','0x1908,t->width,t->height'),
                            ('policy','flags & 0x10u','flags & 0x20u'),
                            ('early_id','release_png();','t->id=id; release_png();'),
                            ('decode','!(t->flags & 2u)','!!(t->flags & 2u)')]:
            text=source.read_text()
            require(text.count(old)==1,'mutant anchor')
            mutant=tmp/'mutant.c'
            mutant.write_text(text.replace(old,new))
            call=machine(compile_model(tmp,mutant,'-O2',cells),cells,False)
            bad=[c for c,want in zip(cases,expected) if call(c)!=want]
            require(bad,tag)
            controls[tag]=dict(count=len(bad),first=bad[0])
    print(json.dumps(dict(apk=APK,runs=runs,cases=len(cases),controls=controls,
        counts=Counter(e[0] for trace,_,_ in expected for e in trace),unicorn=u.__version__,
        sources={n:sha((BASE/n).read_bytes()) for n in ['png_load.c','png_load.h','png_load_check.py','check.py','route_check.py']},
        scope='ARMv7 caller only; external calls observed, synthetic decode/GL results and callback effects'),indent=2))


if __name__=='__main__':
    main()
