"""Run only pinned texture helpers in isolated Unicorn memory. No Android runtime."""
import hashlib, io, itertools, json, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
import unicorn as u
from unicorn import arm_const as a, x86_const as x, mips_const as m
from elftools.elf.elffile import ELFFile

APK = 'd608f4557ad66326de36268b9ab062afec839344e57d85afb6220405ea8cd8c9'
BASE = Path(__file__).resolve().parent
STOP, STACK, OBJ = 0x2000000, 0x2100800, 0x2200100
NAMES = ['_Z13_IsPowerOfTwoi', '_Z20_SetTextureNPOTFlagsP7Texture']
sha = lambda data: hashlib.sha256(data).hexdigest()


def verify(data, abi, candidate=False, records=None):
    elf = ELFFile(io.BytesIO(data))
    table = elf.get_section_by_name('.symtab' if candidate else '.dynsym')
    addresses = [table.get_symbol_by_name(n)[0]['st_value'] for n in
                 (['power', 'mark'] if candidate else NAMES)]
    if abi == 'x86':
        vm = u.Uc(u.UC_ARCH_X86, u.UC_MODE_32)
        pc, sp, ret = x.UC_X86_REG_EIP, x.UC_X86_REG_ESP, x.UC_X86_REG_EAX
    elif abi == 'mips':
        vm = u.Uc(u.UC_ARCH_MIPS, u.UC_MODE_MIPS32 | u.UC_MODE_LITTLE_ENDIAN)
        pc, sp, ret = m.UC_MIPS_REG_PC, m.UC_MIPS_REG_SP, m.UC_MIPS_REG_V0
    else:
        vm = u.Uc(u.UC_ARCH_ARM, u.UC_MODE_ARM)
        pc, sp, ret = a.UC_ARM_REG_PC, a.UC_ARM_REG_SP, a.UC_ARM_REG_R0
    for seg in elf.iter_segments():
        if seg['p_type'] != 'PT_LOAD':
            continue
        addr = seg['p_vaddr']
        lo = addr & ~4095
        vm.mem_map(lo, (addr-lo+seg['p_filesz']+4095)&~4095, u.UC_PROT_READ | u.UC_PROT_EXEC)
        vm.mem_write(addr, seg.data())
    if abi == 'mips' and struct.unpack('<I', vm.mem_read(0x610250, 4))[0] != addresses[0]:
        raise ValueError('unexpected MIPS call binding')
    for page in [STACK & ~4095, OBJ & ~4095, STOP]:
        vm.mem_map(page, 4096)
    events = []

    def access(vm, kind, addr, size, value, ctx):
        events.append(('w' if kind == u.UC_MEM_WRITE else 'r', addr-OBJ, size))
    vm.hook_add((0 if abi == 'mips' else u.UC_HOOK_MEM_READ) | u.UC_HOOK_MEM_WRITE, access, begin=OBJ-16, end=OBJ+47)

    if abi == 'mips':
        # Unicorn 2.1.4 read hooks on jalr delay-slot lw provoke a CPU exception.
        # Check executed load sites and effective addresses, not a memory-read hook.
        loads = {0x1ce870: (m.UC_MIPS_REG_A0, 4), 0x1ce8a0: (m.UC_MIPS_REG_S0, 8),
                 0x1ce87c: (m.UC_MIPS_REG_S0, 16)}
        def load_site(cpu, pc, size, ctx):
            if pc in loads:
                reg, delta = loads[pc]
                events.append(('r', cpu.reg_read(reg) + delta - OBJ, 4))
        vm.hook_add(u.UC_HOOK_CODE, load_site, begin=addresses[1], end=0x1ce8b4)

    def call(addr, arg):
        vm.reg_write(sp, STACK)
        if abi == 'x86':
            vm.mem_write(STACK, struct.pack('<II', STOP, arg))
        elif abi == 'mips':
            vm.reg_write(m.UC_MIPS_REG_A0, arg)
            vm.reg_write(m.UC_MIPS_REG_RA, STOP)
            vm.reg_write(m.UC_MIPS_REG_T9, addr)
        else:
            vm.reg_write(a.UC_ARM_REG_R0, arg)
            vm.reg_write(a.UC_ARM_REG_LR, STOP)
        try:
            vm.emu_start(addr, STOP, count=256)
        except u.UcError as exc:
            raise ValueError((abi, hex(addr), hex(vm.reg_read(pc)), events)) from exc
        if vm.reg_read(pc) != STOP:
            raise ValueError('did not return')
        return vm.reg_read(ret)

    values = sorted({(2**n+d) & 0xffffffff for n in range(33) for d in (-1,0,1)})
    raw = [call(addresses[0], v) for v in values]
    if records is not None:
        records.extend(struct.pack('<I', r) for r in raw)
    for v, r in zip(values, raw):
        if (r & (255 if abi == 'x86' else 0xffffffff)) != int(v.bit_count()==1):
            raise ValueError((abi, v, r))
    dims = [0,1,2,3,255,256,257,0x80000000,0xffffffff]
    cases = 0
    for width, height, flags in itertools.product(dims, dims, [0,4,0xa5a50003,0xffffffff]):
        buf = bytearray([0x5a]*64)
        struct.pack_into('<II', buf, 20, width, height)
        struct.pack_into('<I', buf, 32, flags)
        vm.mem_write(OBJ-16, bytes(buf))
        events.clear()
        call(addresses[1], OBJ)
        trace = [('r',4,4)]
        if width.bit_count()==1:
            trace.append(('r',8,4))
        if width.bit_count()!=1 or height.bit_count()!=1:
            trace.extend([('r',16,4),('w',16,4)])
            struct.pack_into('<I', buf, 32, flags | 4)

        if vm.mem_read(OBJ-16,64) != buf or trace != events:
            raise ValueError((abi, width, height, flags, trace, events))
        if records is not None:
            records.append(bytes(vm.mem_read(OBJ-16, 64)))
        cases += 1
    return dict(sha256=sha(data), entries=list(map(hex,addresses)), scalar=len(values),
                texture=cases, raw_512=hex(raw[values.index(512)]))


def main():
    data = Path(sys.argv[1]).read_bytes()
    if sha(data) != APK:
        raise ValueError('wrong APK')
    results = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for abi in ('x86','mips','armeabi','armeabi-v7a'):
            results[abi] = verify(z.read('lib/'+abi+'/libyoyo.so'), abi)
    source = BASE / 'npot.c'
    with tempfile.TemporaryDirectory() as tmp:
        for opt in ['-O0','-O2']:
            out = Path(tmp)/'model.elf'
            subprocess.run(['clang','--target=armv7a-none-eabi','-marm',opt,'-ffreestanding',
                            '-nostdlib','-Wl,-e,mark',str(source),'-o',str(out)],check=True)
            results[opt] = verify(out.read_bytes(),'arm',True)
        controls = {}
        for name, old, new in [('signed', 'bits != 0', 'value > 0'),
                               ('overwrite', 'flags |= 4u', 'flags = 4u'),
                               ('eager', ' || ', ' | ')]:
            text = source.read_text()
            if text.count(old) != 1:
                raise ValueError('mutation anchor drift')
            mutant = Path(tmp)/'mutant.c'
            mutant.write_text(text.replace(old, new))
            subprocess.run(['clang','--target=armv7a-none-eabi','-marm','-O2','-ffreestanding',
                            '-nostdlib','-Wl,-e,mark',str(mutant),'-o',str(out)],check=True)
            try:
                verify(out.read_bytes(), 'arm', True)
            except ValueError as error:
                witness = error.args[0]
                if not isinstance(witness, tuple) or len(witness) != (3 if name == 'signed' else 6):
                    raise
                controls[name] = witness
            else:
                raise ValueError('undetected mutant: '+name)
    print(json.dumps(dict(apk=APK, source=sha(source.read_bytes()), unicorn=u.__version__,
                          harness=sha(Path(__file__).read_bytes()), controls=controls,
                          results=results),indent=2))


if __name__ == '__main__':
    main()
