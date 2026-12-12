"""ReadPNGFile ARMv7 differential, synthetic decoder/allocator/half boundaries."""
import io, itertools, json, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import APK, BASE, sha, STOP, STACK, OBJ
from route_check import require, pages

SCALE, CURRENT = 0x3f5028, 0x532fcc
DATA, PIX, W, H = OBJ+128, OBJ+256, OBJ+64, OBJ+68
CALLS = dict(allocate_png=0x27c524,delete_png=0x27d1d0,decode_png=0x189e80,half_rgba=0x18923c)


def build(tmp,source,opt):
    defs = dict(CALLS,texture_scale=SCALE,current_png=CURRENT)
    out=tmp/'model'
    subprocess.run(['clang','--target=armv7a-none-eabi','-mcpu=cortex-a15','-marm',opt,
        '-ffreestanding','-nostdlib','-Wl,-Ttext=0x900000','-Wl,-e,read_file',
        *['-Wl,--defsym='+k+'='+hex(v) for k,v in defs.items()],str(source),'-o',str(out)],check=True)
    return out.read_bytes()


def machine(data,original):
    elf=ELFFile(io.BytesIO(data))
    vm=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    mapped=set()
    def reserve(va,n):
        for p in range(va&~4095,va+n,4096):
            if p not in mapped:
                vm.mem_map(p,4096)
                mapped.add(p)
    for seg in elf.iter_segments():
        if seg['p_type']=='PT_LOAD':
            reserve(seg['p_vaddr'],seg['p_memsz'])
            vm.mem_write(seg['p_vaddr'],seg.data())
    for p in [STACK,STOP,OBJ,SCALE,CURRENT,*CALLS.values()]: reserve(p,4)
    def word(p): return struct.unpack('<I',vm.mem_read(p,4))[0]
    def put(p,v): vm.mem_write(p,struct.pack('<I',v & 0xffffffff))
    def reg(i): return vm.reg_read(a.UC_ARM_REG_R0+i)
    def entry(pc):
        vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.reg_write(a.UC_ARM_REG_SP,STACK)
        vm.emu_start(pc,STOP,count=4096)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
    if original:
        for literal,pc,cell in [(0x18a3a8,0x18a268,CURRENT),(0x18a3ac,0x18a26c,SCALE),(0x11c6c0,0x11c698,SCALE)]:
            require(word(pc+8+word(literal))==cell,'GOT target')
        require(word(SCALE)==1,'ELF scale')
        # Execute the setter with only YYGetInt32 replaced by a positive scalar.
        def scalar(cpu,pc,size,ctx):
            require(reg(0)==DATA and reg(1)==0,'setter argument')
            cpu.reg_write(a.UC_ARM_REG_R0,word(DATA))
            cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
        vm.hook_add(u.UC_HOOK_CODE,scalar,begin=0xce870,end=0xce870)
        for n in [2,3,4,1]:
            put(STACK,DATA); put(DATA,n); entry(0x11c67c)
            require(word(SCALE)==n,'setter store')
    trace=[]
    width=height=0
    mode=''
    def observer(cpu,pc,size,ctx):
        rv=0
        if pc==CALLS['allocate_png']:
            require(reg(0)==40 and word(CURRENT)==0,'allocate')
            trace.append('new'); rv=OBJ
        elif pc==CALLS['decode_png']:
            require(reg(0)==OBJ and word(CURRENT)==OBJ,'publication')
            require([word(OBJ+i) for i in (0,4,8,32,36)]==[0xa5a5a500,DATA,731,0,0],'initial fields')
            trace.append('decode'); rv=int(mode!='failure')
            if rv:
                put(OBJ+12,width); put(OBJ+16,height); put(OBJ+32,PIX)
        elif pc==CALLS['delete_png']:
            require(reg(0)==word(CURRENT)==OBJ,'delete before clearing')
            trace.append('delete')
        else:
            sp=cpu.reg_read(a.UC_ARM_REG_SP)
            require(reg(2)==word(sp+4)==PIX and word(CURRENT)==OBJ,'in-place')
            require((reg(3),word(sp))==(word(OBJ+12),word(OBJ+16)),'half source')
            trace.append([reg(0),reg(1),reg(3),word(sp)])
        cpu.reg_write(a.UC_ARM_REG_R0,rv)
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for addr in CALLS.values(): vm.hook_add(u.UC_HOOK_CODE,observer,begin=addr,end=addr)
    def run(case):
        nonlocal width,height,mode
        (width,height),factor,allow,mode=case
        trace.clear()
        vm.mem_write(OBJ,b'\xa5'*80)
        put(SCALE,factor); put(CURRENT,OBJ if mode=='cached' else 0)
        if mode=='cached':
            put(OBJ+12,width); put(OBJ+16,height); put(OBJ+32,PIX)
        for i,value in enumerate([DATA,731,W,H]): vm.reg_write(a.UC_ARM_REG_R0+i,value)
        put(STACK,allow)
        entry(0x18a24c if original else elf['e_entry'])
        return [list(trace),word(CURRENT),reg(0),word(W),word(H),bytes(vm.mem_read(OBJ,40)).hex()]
    return run


def main():
    apk=Path(sys.argv[1]).read_bytes()
    require(sha(apk)==APK,'APK')
    with zipfile.ZipFile(io.BytesIO(apk)) as z:
        so=z.read('lib/armeabi-v7a/libyoyo.so')
        dims=pages(z.read('assets/game.droid'))+[(13,7),(1,8),(8,1),(1,1)]
    cases=list(itertools.product(dims,[1,2,3,4],[0,1],['fresh','cached','failure']))
    original=machine(so,True)
    ref=[original(c) for c in cases]
    def digest(rows): return sha(json.dumps(rows).encode())
    runs={'original':digest(ref)}
    src=BASE/'png_read.c'
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        for opt in ('-O0','-O2'):
            model=machine(build(tmp,src,opt),False)
            out=[model(c) for c in cases]
            if out!=ref:
                i=next(j for j in range(len(out)) if out[j]!=ref[j])
                raise ValueError((opt,cases[i],ref[i],out[i]))
            runs[opt]=digest(out)
        controls={}
        for tag,old,new in [('inverted','if (!allow_scale)','if (allow_scale)'),('once','f->width/factor','f->width'),('early_clear','delete_png(current_png);','current_png=0;')]:
            text=src.read_text()
            require(text.count(old)==1,'anchor')
            f=tmp/'mutant.c'; f.write_text(text.replace(old,new))
            model=machine(build(tmp,f,'-O2'),False)
            bad=[c for c,want in zip(cases,ref) if model(c)!=want]
            require(bad,tag); controls[tag]=len(bad)
    witnesses=[(case,row[:5]) for case,row in zip(cases,ref) if case[0]==(1024,1024) and case[1]==2]
    print(json.dumps(dict(apk=APK,so=sha(so),runs=runs,cases=len(cases),controls=controls,witnesses=witnesses,
        sources={s:sha((BASE/s).read_bytes()) for s in ['png_read.c','png_read_check.py','route_check.py','check.py']},
        scope='ARMv7 ReadPNGFile caller. Synthetic decode, half, allocation, delete and setter input. Positive factors only.'),indent=2))


if __name__=='__main__':
    main()
