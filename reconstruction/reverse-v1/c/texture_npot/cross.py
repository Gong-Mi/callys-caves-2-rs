"""Cross-run pinned NPOT helpers and C; compare every record, not just summaries."""
import io, itertools, json, struct, subprocess, sys, tempfile, zipfile
from elftools.elf.elffile import ELFFile
from pathlib import Path
from check import APK, BASE, NAMES, sha, verify, u

TARGETS = {
    'x86': ('i386-linux-gnu', 'qemu-i386', ['-mno-sse'], """
 call drive
 mov %eax,%edx
 mov $output,%ecx
 mov $1,%ebx
 mov $4,%eax
 int $0x80
 xor %ebx,%ebx
 mov $1,%eax
 int $0x80"""),
    'mips': ('mipsel-linux-gnu', 'qemu-mipsel', ['-march=mips32','-mno-abicalls','-G0'], """
 .set noreorder
 addiu $sp,$sp,-32
 jal drive
 nop
 move $6,$2
 la $5,output
 li $4,1
 li $2,4004
 syscall
 move $4,$zero
 li $2,4001
 syscall"""),
    'armeabi': ('armv5te-linux-gnueabi','qemu-arm',['-marm'], """
 bl drive
 mov r2,r0
 ldr r1,=output
 mov r0,#1
 mov r7,#4
 svc #0
 mov r0,#0
 mov r7,#1
 svc #0""")}
TARGETS['armeabi-v7a'] = ('armv7a-linux-gnueabi', *TARGETS['armeabi'][1:])
VALUES = sorted({(2**n+d) & 0xffffffff for n in range(33) for d in (-1,0,1)})
DIMS = [0,1,2,3,255,256,257,0x80000000,0xffffffff]
INPUTS = list(itertools.product(DIMS,DIMS,[0,4,0xa5a50003,0xffffffff]))
WORDS = len(VALUES)+16*len(INPUTS)


def region(elf, addr, size):
    for seg in elf.iter_segments():
        off = addr-seg['p_vaddr']
        if seg['p_type']=='PT_LOAD' and 0 <= off and off+size <= seg['p_filesz']:
            return seg.data()[off:off+size]
    raise ValueError(hex(addr))


def vectors(tmp):
    (tmp/'vectors.h').write_text('#define OUTPUT_WORDS %d\n' % WORDS +
        'static const uint32_t values[] = {' + ','.join(map(hex,VALUES)) + '};\n' +
        'static const uint32_t inputs[][3] = {' +
        ','.join('{'+','.join(map(hex,row))+'}' for row in INPUTS) + '};\n')


def build(tmp, abi, data, opt):
    triple, emulator, flags, start = TARGETS[abi]
    asm = '.text\n.global _start\n_start:\n' + start + '\n'
    chunks = []
    elf = ELFFile(io.BytesIO(data))
    if opt == 'original':
        for name, label in zip(NAMES, ['original_power','original_mark']):
            sym = elf.get_section_by_name('.dynsym').get_symbol_by_name(name)[0]
            chunks.append((sym['st_value'],sym['st_size'],label))
        if abi == 'mips':
            chunks.append((0x610250,4,'slot'))
            # MIPS PIC caller computes gp from t9. Use an ABI wrapper, not a direct jal.
            chunks[1] = (*chunks[1][:2], 'pic_mark')
            asm += '.globl original_mark\noriginal_mark:\n la $25,pic_mark\n jr $25\n nop\n'
        if abi == 'x86':
            chunks.append((0xbb3cb,12,'pc_thunk'))
    args = ['clang','--target='+triple,*flags,'-fno-pic','-fno-pie','-fno-strict-aliasing',
            '-ffreestanding','-fno-stack-protector','-nostdlib','-static','-fuse-ld=lld',
            '-Wl,--image-base=0x10000','-Wl,-Ttext=0x1000000','-Wl,-e,_start','-I.',str(BASE/'guest.c')]
    if chunks:
        args += ['-DORIGINAL','-O2']
    else:
        args += [opt,str(BASE/'npot.c')]
    for addr,size,label in chunks:
        payload = region(elf,addr,size)
        asm += f'.section .orig{label},"ax"\n.global {label}\n{label}:\n.byte ' + ','.join(map(str,payload))+'\n'
        args.append(f'-Wl,--section-start=.orig{label}={addr:#x}')
    (tmp/'start.S').write_text(asm)
    subprocess.run(args+['start.S','-o','guest'],cwd=tmp,check=True,timeout=30)
    binary = (tmp/'guest').read_bytes()
    linked = ELFFile(io.BytesIO(binary))
    for addr,size,_ in chunks:
        if region(linked,addr,size) != region(elf,addr,size):
            raise ValueError('original bytes changed')
    out = subprocess.check_output([emulator,'./guest'],cwd=tmp,timeout=10)
    if len(out) != WORDS*4:
        raise ValueError((abi,opt,len(out)))
    return out, sha(binary)


def main():
    apk = Path(sys.argv[1]).read_bytes()
    if sha(apk) != APK:
        raise ValueError('wrong input')
    result = {}
    with zipfile.ZipFile(io.BytesIO(apk)) as z, tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        vectors(tmp)
        for abi, (_,emulator,_,_) in TARGETS.items():
            data = z.read('lib/'+abi+'/libyoyo.so')
            records = []
            verify(data,abi,records=records)
            reference = b''.join(records)
            row: dict = dict(so=sha(data),unicorn_raw=sha(reference),
                qemu=subprocess.check_output([emulator,'--version'],text=True).splitlines()[0])
            result[abi] = row
            for opt in ['original','-O0','-O2']:
                out, guest = build(tmp,abi,data,opt)
                expected = bytearray(reference)
                if opt != 'original' and abi == 'x86':
                    for i in range(len(VALUES)):
                        expected[4*i+1:4*i+4] = bytes(3)
                if out != expected:
                    pos = next(i for i,(v,w) in enumerate(zip(out,expected)) if v!=w)
                    raise ValueError((abi,opt,pos,out[pos],expected[pos]))
                raw = struct.unpack_from('<%dI' % len(VALUES), out)
                row[opt] = dict(guest=guest, raw=sha(out), raw512=hex(raw[VALUES.index(512)]),
                                high_nonzero=sum(v > 255 for v in raw),
                                texture_sha256=sha(out[4*len(VALUES):]))
    if len({v['-O2']['raw'] for v in result.values()}) != 1:
        raise ValueError('cross-ABI C output mismatch')
    print(json.dumps(dict(apk=APK,unicorn=u.__version__,scalar=len(VALUES),texture=len(INPUTS),
        clang=subprocess.check_output(['clang','--version'],text=True).splitlines()[0],
        inputs={name:sha((BASE/name).read_bytes()) for name in ['cross.py','check.py','guest.c','npot.c']},
        results=result),indent=2))


if __name__ == '__main__':
    main()
