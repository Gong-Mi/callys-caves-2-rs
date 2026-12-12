"""Pinned original size helpers versus C. No Android initialization or GL context."""
import io, itertools, json, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from check import APK, BASE, sha, u, x, m, a, STOP, STACK
from cross import TARGETS, region

SLOTS = {'armeabi-v7a':0x3f0418, 'armeabi':0x41e41c, 'x86':0x522440, 'mips':0x6102cc}
NAMES = {'size_for':'_Z11GetPOW2Sizei', 'max_size':'_ZN8Graphics17GetMaxTextureSizeEv',
         'texture_limit':'MAX_TEXTURE_SIZE'}
LIMITS = [-1,0,1,2,3,511,512,1000,1024,2048,4096,2048,1<<30,2147483647]
SIZES = sorted({-2147483648,-1,0,1000,2147483647} |
               {2**i+j for i in range(31) for j in (-1,0,1)})
PAIRS = [(c,n) for c,n in itertools.product(LIMITS,SIZES)
         if not (c >= 1<<30 and n > 1<<30)]


def reference(c,n):
    return min(c, 1 << (max(n,1)-1).bit_length())


def extract(abi, data):
    elf = ELFFile(io.BytesIO(data))
    table = elf.get_section_by_name('.dynsym')
    chunks = {}
    for label, name in NAMES.items():
        sym, = table.get_symbol_by_name(name)
        addr = sym['st_value']
        chunks[label] = addr, region(elf,addr,sym['st_size'])
    slot = SLOTS[abi]
    chunks['limit_slot'] = slot, region(elf,slot,4)
    if chunks['limit_slot'][1] != struct.pack('<I',chunks['texture_limit'][0]):
        raise ValueError('limit slot mismatch')
    if abi == 'x86':
        for addr,size in [(0xbb3cb,12),(0xc3115,4)]:
            chunks['thunk%d'%addr] = addr,region(elf,addr,size)
    return chunks


def original(abi, chunks):
    if abi=='mips':
        vm = u.Uc(u.UC_ARCH_MIPS,u.UC_MODE_MIPS32|u.UC_MODE_LITTLE_ENDIAN)
        pc,ret = m.UC_MIPS_REG_PC,m.UC_MIPS_REG_V0
    elif abi=='x86':
        vm = u.Uc(u.UC_ARCH_X86,u.UC_MODE_32)
        pc,ret = x.UC_X86_REG_EIP,x.UC_X86_REG_EAX
    else:
        vm = u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
        pc,ret = a.UC_ARM_REG_PC,a.UC_ARM_REG_R0
    limit = chunks['texture_limit'][0]
    pages = {STOP,STACK & ~4095}
    for addr,b in chunks.values():
        pages.update(range(addr & ~4095,addr+len(b),4096))
    for page in pages:
        vm.mem_map(page,4096)
    for addr,b in chunks.values():
        vm.mem_write(addr,b)

    def call(label,n):
        entry = chunks[label][0]
        if abi=='mips':
            vm.reg_write(m.UC_MIPS_REG_T9,entry)
            vm.reg_write(m.UC_MIPS_REG_RA,STOP)
            vm.reg_write(m.UC_MIPS_REG_A0,n & 0xffffffff)
        elif abi=='x86':
            vm.reg_write(x.UC_X86_REG_ESP,STACK)
            vm.mem_write(STACK,struct.pack('<Ii',STOP,n))
        else:
            vm.reg_write(a.UC_ARM_REG_LR,STOP)
            vm.reg_write(a.UC_ARM_REG_R0,n & 0xffffffff)
        vm.emu_start(entry,STOP,count=512)
        if vm.reg_read(pc)!=STOP:
            raise ValueError((abi,label,n,'instruction budget'))
        return struct.pack('<I',vm.reg_read(ret))

    output = bytearray(call('max_size',0))
    for cap,n in PAIRS:
        vm.mem_write(limit,struct.pack('<i',cap))
        output += call('max_size',0) + call('size_for',n) + vm.mem_read(limit,4)
    return bytes(output)


def guest(tmp,abi,chunks,opt,source):
    triple,exe,flags,start = TARGETS[abi]
    asm = '.text\n.global _start\n_start:\n'+start+'\n'
    args = ['clang','--target='+triple,*flags,'-fno-pic','-fno-pie','-ffreestanding',
            '-fno-stack-protector','-nostdlib','-static','-fuse-ld=lld','-I.',
            '-Wl,--image-base=0x10000','-Wl,-Ttext=0x1000000','-Wl,-e,_start',
            str(BASE/'size_guest.c')]
    if opt=='original':
        args.append('-O2')
        for name,(addr,b) in chunks.items():
            label = name
            if abi=='mips' and name in ('max_size','size_for'):
                label = 'pic_'+name
                asm += f'.text\n.globl {name}\n{name}:\n la $25,{label}\n jr $25\n nop\n'
            attrs = 'aw' if name=='texture_limit' else 'ax'
            asm += f'.section .part{name},"{attrs}"\n.global {label}\n{label}:\n.byte '+','.join(map(str,b))+'\n'
            args.append(f'-Wl,--section-start=.part{name}={addr:#x}')
    else:
        args.extend([opt,str(source)])
    (tmp/'start.S').write_text(asm)
    subprocess.run(args+['start.S','-o','guest'],cwd=tmp,timeout=30,check=True)
    binary = (tmp/'guest').read_bytes()
    if opt=='original':
        linked = ELFFile(io.BytesIO(binary))
        for addr,b in chunks.values():
            if region(linked,addr,len(b))!=b:
                raise ValueError('linked bytes drift')
    out = subprocess.check_output([exe,'./guest'],cwd=tmp,timeout=10)
    if len(out) != 4+12*len(PAIRS):
        raise ValueError('short result')
    return out,sha(binary)


def main():
    raw = Path(sys.argv[1]).read_bytes()
    if sha(raw)!=APK:
        raise ValueError('unexpected APK')
    expected = struct.pack('<i',2048)+b''.join(struct.pack('<iii',c,reference(c,n),c) for c,n in PAIRS)
    results = {}
    source = BASE/'size.c'
    with tempfile.TemporaryDirectory() as scratch, zipfile.ZipFile(io.BytesIO(raw)) as z:
        tmp = Path(scratch)
        (tmp/'size_inputs.h').write_text('static const int32_t pairs[][2] = {' +
            ','.join('{%d,%d}'%pair for pair in PAIRS)+'};\n')
        for abi,(_,exe,_,_) in TARGETS.items():
            so = z.read('lib/'+abi+'/libyoyo.so')
            chunks = extract(abi,so)
            ref = original(abi,chunks)
            if ref != expected:
                raise ValueError((abi,'independent formula mismatch'))
            row = dict(so=sha(so),unicorn=sha(ref),addresses={k:hex(v[0]) for k,v in chunks.items()},
                       qemu=subprocess.check_output([exe,'--version'],text=True).splitlines()[0])
            for opt in ['original','-O0','-O2']:
                output,digest = guest(tmp,abi,chunks,opt,source)
                if output!=ref:
                    raise ValueError((abi,opt,'output differs'))
                row[opt] = dict(elf=digest,output=sha(output))
            results[abi] = row
        controls = {}
        for tag,old,new in [('fixed_cap','const int32_t cap = texture_limit;', 'const int32_t cap = 2048;'),
                            ('round_down','> cap) return cap;', '> cap) return (int32_t)(v >> 1);'),
                            ('stale_getter','return texture_limit;', 'return 2048;')]:
            text = source.read_text()
            if text.count(old)!=1:
                raise ValueError('mutant anchor drift')
            mutant = tmp/'mutant.c'
            mutant.write_text(text.replace(old,new))
            bad,_ = guest(tmp,'armeabi-v7a',{},'-O2',mutant)
            bad_rows = [i for i in range(len(PAIRS)) if bad[4+i*12:16+i*12]!=expected[4+i*12:16+i*12]]
            if not bad_rows:
                raise ValueError('mutant escaped: '+tag)
            controls[tag] = dict(rejected=len(bad_rows),first=PAIRS[bad_rows[0]])
        if set(results) != set(SLOTS):
            raise ValueError('missing ABI')
        witnesses = {}
        for pair in [(1000,513),(2048,0),(2048,2049),(0,512),(-1,2),(1024,513)]:
            witnesses[str(pair)] = struct.unpack_from('<iii',expected,4+PAIRS.index(pair)*12)
    print(json.dumps(dict(apk=APK,results=results,pairs=len(PAIRS),unique=len(set(PAIRS)),
                          witnesses=witnesses,controls=controls,
                          vector_sha=sha(expected),unicorn=u.__version__,
                          clang=subprocess.check_output(['clang','--version'],text=True).splitlines()[0],
                          excluded=[(c,n) for c in LIMITS for n in SIZES if (c,n) not in PAIRS],
                          sources={n:sha((BASE/n).read_bytes()) for n in
                                   ('size.c','size_guest.c','size_cross.py','cross.py','check.py')}),indent=2))


if __name__=='__main__':
    main()
