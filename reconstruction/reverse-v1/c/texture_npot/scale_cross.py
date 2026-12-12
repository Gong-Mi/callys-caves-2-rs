"""Four-ABI ScaleTexture pixel differential. No APK execution or GL calls."""
import io, itertools, json, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from check import APK, BASE, sha, u, a, m, x, STOP, STACK
from cross import TARGETS, region

# GOT console pointer, format string VA. Zero-bias, pinned images only.
SITES = {'armeabi-v7a':(0x3ed71c,0x34ba0c), 'armeabi':(0x41b720,0x3789b0),
         'mips':(0x60f034,0x460510), 'x86':(0x51f748,0x3e8f94)}
FMT = b'ScaleTexture( %d, %d, 0x%X, %d,%d, 0x%X\n\0'
DIMS = list(itertools.product(range(1,7),repeat=4)) + [
    (13,7,19,11),(19,11,13,7),(257,1,256,1),(1,257,1,256),
    (6,1,2,1),(1,6,1,2),(1000,1,513,1),(1,513,1,1000)]
DIMS = list(dict.fromkeys(DIMS))
PIXELS = sum(w*h for w,h,_,_ in DIMS)
WORDS = PIXELS + 3*len(DIMS)


def expected(mode):
    out = []
    def sample(i,src,dst):
        if mode == 'ratio':
            return i*src//dst
        if mode == 'center':
            return (2*i+1)*src//(2*dst)
        return i*((src*65536)//dst)//65536
    for w,h,sw,sh in DIMS:
        out.extend([1,0xdeadbeef])
        for y in range(h):
            for x0 in range(w):
                i = sample(y,sh,h)*sw + sample(x0,sw,w) + 1
                out.append((i*0x9e3779b1 & 0xffffffff)^0xa51ce709)
        out.append(0xdeadbeef)
    return struct.pack('<%dI'%WORDS,*out)


def describe(ref,out):
    if len(out)!=len(ref):
        raise ValueError(('output size',len(out),len(ref)))
    changes = pixels = pos = 0
    first = None
    for dims in DIMS:
        w,h,_,_ = dims
        end = pos + (w*h+3)*4
        if ref[pos:end]!=out[pos:end]:
            changes += 1
            for i in range(pos,end,4):
                if ref[i:i+4]!=out[i:i+4]:
                    j = (i-pos)//4-2
                    if j<0 or j>=w*h:
                        raise ValueError(('callback/source/guard mismatch',dims,j))
                    pixels += 1
                    if first is None:
                        first = [dims,j%w,j//w]
        pos=end
    return dict(cases=changes,pixels=pixels,first=first)


def build(tmp,abi,data,opt):
    triple,exe,flags,start = TARGETS[abi]
    asm = '.text\n.global _start\n_start:\n'+start+'\n'
    elf = ELFFile(io.BytesIO(data))
    table = elf.get_section_by_name('.dynsym')
    slot,fmt = SITES[abi]
    cell, = table.get_symbol_by_name('dbg_csol')
    if region(elf,slot,4)!=struct.pack('<I',cell['st_value']) or region(elf,fmt,len(FMT))!=FMT:
        raise ValueError('console or format drift')
    chunks = []
    def add(name,label):
        symbol, = table.get_symbol_by_name(name)
        chunks.append((symbol['st_value'],symbol['st_size'],label))
    args = ['clang','--target='+triple,*flags,'-fno-pic','-fno-pie','-fno-strict-aliasing',
            '-ffreestanding','-fno-stack-protector','-fno-vectorize','-fno-slp-vectorize',
            '-nostdlib','-static','-fuse-ld=lld','-I.', '-Wl,--image-base=0x10000',
            '-Wl,-Ttext=0x1000000','-Wl,-e,_start',str(BASE/'scale_guest.c')]
    if opt=='original':
        args.extend(['-O2',f"-Wl,--section-start=.debugcell={cell['st_value']:#x}"])
        add('_Z12ScaleTextureiiPjiiS_', 'scale_pic' if abi=='mips' else 'scale')
        chunks.extend([(slot,4,'slot'),(fmt,len(FMT),'fmt_orig')])
        if abi=='mips':
            chunks.append((0x60ef64,4,'fmt_page'))
            asm += '.globl scale\nscale:\n la $25,scale_pic\n jr $25\n nop\n'
        if abi=='x86':
            chunks.append((0xbb3cb,12,'thunk'))
        if abi.startswith('arm'):
            add('__divsi3','orig_div')
    else:
        args.extend([opt,str(BASE/'scale.c')])
        if abi.startswith('arm'):
            args.append('-mcpu=cortex-a15')
    for addr,size,label in chunks:
        payload = region(elf,addr,size)
        asm += f'.section .part{label},"ax"\n.global {label}\n{label}:\n.byte '+','.join(map(str,payload))+'\n'
        args.append(f'-Wl,--section-start=.part{label}={addr:#x}')
    (tmp/'start.S').write_text(asm)
    subprocess.run(args+['start.S','-o','guest'],cwd=tmp,timeout=30,check=True)
    binary = (tmp/'guest').read_bytes()
    linked = ELFFile(io.BytesIO(binary))
    for addr,size,_ in chunks:
        if region(linked,addr,size)!=region(elf,addr,size):
            raise ValueError('linked bytes differ')
    with (tmp/'stream').open('wb') as out:
        subprocess.run([exe,'./guest'],stdout=out,cwd=tmp,timeout=15,check=True)
    return binary,(tmp/'stream').read_bytes()


def unicorn_run(abi,binary):
    elf = ELFFile(io.BytesIO(binary))
    def addr(name):
        sym, = elf.get_section_by_name('.symtab').get_symbol_by_name(name)
        return sym['st_value']
    if abi=='mips':
        vm = u.Uc(u.UC_ARCH_MIPS,u.UC_MODE_MIPS32|u.UC_MODE_LITTLE_ENDIAN)
        pc,sp,ret = m.UC_MIPS_REG_PC,m.UC_MIPS_REG_SP,m.UC_MIPS_REG_V0
        vm.reg_write(m.UC_MIPS_REG_RA,STOP)
    elif abi=='x86':
        vm = u.Uc(u.UC_ARCH_X86,u.UC_MODE_32)
        pc,sp,ret = x.UC_X86_REG_EIP,x.UC_X86_REG_ESP,x.UC_X86_REG_EAX
    else:
        vm = u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
        pc,sp,ret = a.UC_ARM_REG_PC,a.UC_ARM_REG_SP,a.UC_ARM_REG_R0
        vm.reg_write(a.UC_ARM_REG_LR,STOP)
    pages=set()
    for seg in elf.iter_segments():
        if seg['p_type']!='PT_LOAD':
            continue
        va = seg['p_vaddr']
        for page in range(va & ~4095,va+seg['p_memsz'],4096):
            if page not in pages:
                vm.mem_map(page,4096)
                pages.add(page)
        vm.mem_write(va,seg.data())
    vm.mem_map(STOP,4096)
    vm.mem_map(STACK-0x1800,0x2000)
    vm.reg_write(sp,STACK-4 if abi=='x86' else STACK)
    if abi=='x86':
        vm.mem_write(STACK-4,struct.pack('<I',STOP))
    vm.emu_start(addr('drive'),STOP,count=15000000)
    if vm.reg_read(pc)!=STOP or vm.reg_read(ret)!=4*WORDS:
        raise ValueError(('guest incomplete',abi))
    return bytes(vm.mem_read(addr('output'),4*WORDS))


def main():
    raw = Path(sys.argv[1]).read_bytes()
    if sha(raw)!=APK:
        raise ValueError('unexpected APK')
    ref = expected('fixed')
    result = {}
    with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(io.BytesIO(raw)) as z:
        tmp = Path(directory)
        (tmp/'scale_inputs.h').write_text('#define CAP %d\n#define WORDS %d\nstatic const int dims[][4] = {'%
            (max(sw*sh for _,_,sw,sh in DIMS),WORDS)+','.join('{%d,%d,%d,%d}'%v for v in DIMS)+'};\n')
        for abi,(_,exe,_,_) in TARGETS.items():
            data=z.read('lib/'+abi+'/libyoyo.so')
            row={'so':sha(data),'qemu':subprocess.check_output([exe,'--version'],text=True).splitlines()[0]}
            for opt in ['original','-O0','-O2']:
                binary,out=build(tmp,abi,data,opt)
                if out!=ref:
                    raise ValueError((abi,opt,describe(ref,out)))
                if opt=='original':
                    other=unicorn_run(abi,binary)
                    if other!=out:
                        raise ValueError((abi,'Unicorn',describe(out,other)))
                    row['unicorn']=sha(other)
                row[opt]={'elf':sha(binary),'output':sha(out)}
            result[abi]=row
    controls={k:describe(ref,expected(k)) for k in ('ratio','center')}
    if not all(x['pixels'] for x in controls.values()):
        raise ValueError('insensitive vectors')
    print(json.dumps(dict(apk=APK,cases=len(DIMS),pixels=PIXELS,results=result,controls=controls,
        unicorn=u.__version__,clang=subprocess.check_output(['clang','--version'],text=True).splitlines()[0],
        sources={n:sha((BASE/n).read_bytes()) for n in ['scale.c','scale_guest.c','scale_cross.py','cross.py','check.py']}),indent=2))


if __name__=='__main__':
    main()
