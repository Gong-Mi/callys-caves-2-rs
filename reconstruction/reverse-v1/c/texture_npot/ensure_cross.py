"""Compare the four original ensure gates; flush/create are observed call boundaries."""
import io, itertools, json, struct, sys, zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a, mips_const as m, x86_const as x
from check import APK, STOP, STACK, OBJ, sha
from life_check import TRIGGER


def probe(data, abi) -> dict:
    lr, args = None, []  # x86 uses the stack instead
    elf = ELFFile(io.BytesIO(data))
    table = elf.get_section_by_name('.dynsym')
    def addr(name):
        sym, = table.get_symbol_by_name(name)
        return sym['st_value']
    entry = addr('_Z23_CreateTextureIfInvalidP7Textureb10eMipEnable')
    flush = addr('_ZN8Graphics12FlushTextureEPv')
    create = addr('_Z14_CreateTextureP7Textureb10eMipEnable')
    if abi == 'x86':
        vm = u.Uc(u.UC_ARCH_X86,u.UC_MODE_32)
        pc,sp = x.UC_X86_REG_EIP,x.UC_X86_REG_ESP
    elif abi == 'mips':
        vm = u.Uc(u.UC_ARCH_MIPS,u.UC_MODE_MIPS32 | u.UC_MODE_LITTLE_ENDIAN)
        pc,sp,lr = m.UC_MIPS_REG_PC,m.UC_MIPS_REG_SP,m.UC_MIPS_REG_RA
        args = [m.UC_MIPS_REG_A0,m.UC_MIPS_REG_A1,m.UC_MIPS_REG_A2]
    else:
        vm = u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
        pc,sp,lr = a.UC_ARM_REG_PC,a.UC_ARM_REG_SP,a.UC_ARM_REG_LR
        args = [a.UC_ARM_REG_R0,a.UC_ARM_REG_R1,a.UC_ARM_REG_R2]
    for seg in elf.iter_segments():
        if seg['p_type']=='PT_LOAD':
            va=seg['p_vaddr']
            lo=va & ~4095
            vm.mem_map(lo,(va-lo+seg['p_memsz']+4095)&~4095)
            vm.mem_write(va,seg.data())
    for page in (STOP,STACK&~4095,OBJ&~4095):
        vm.mem_map(page,4096)
    trace=[]
    def observe(cpu,where,size,ctx):
        if abi=='x86':
            top=cpu.reg_read(sp)
            link,*values=struct.unpack('<4I',cpu.mem_read(top,16))
            cpu.reg_write(sp,top+4)
        else:
            link=cpu.reg_read(lr)
            values=[cpu.reg_read(reg) for reg in args]
        trace.append(('flush',values[0]) if where==flush else ('create',*values))
        cpu.reg_write(pc,link)
    for boundary in (flush,create):
        vm.hook_add(u.UC_HOOK_CODE,observe,begin=boundary,end=boundary)

    def call(pointer,flags,handle,boolean,mip):
        trace.clear()
        vm.mem_write(OBJ+16,struct.pack('<II',flags,handle))
        vm.reg_write(sp,STACK)
        values=[pointer,boolean,mip&0xffffffff]
        if abi=='x86':
            vm.mem_write(STACK,struct.pack('<4I',STOP,*values))
        else:
            vm.reg_write(lr,STOP)
            if abi=='mips':
                vm.reg_write(m.UC_MIPS_REG_T9,entry)
            for reg,value in zip(args,values):
                vm.reg_write(reg,value)
        vm.emu_start(entry,STOP,count=256)
        if vm.reg_read(pc)!=STOP or vm.reg_read(sp)!=STACK+(4 if abi=='x86' else 0):
            raise ValueError((abi,'incomplete return',trace))
        return list(trace)

    decisions=[]
    for f,h,b,k in itertools.product(range(256),[0,7,0xffffffff],[0,1],[-1,0,1,2,3]):
        actual=call(OBJ,f,h,b,k)
        expected=[]
        if h==0xffffffff or (f>>4 & 7) in TRIGGER.get(k,set()):
            expected=[('flush',OBJ),('create',OBJ,b,k&0xffffffff)]
        if actual!=expected:
            raise ValueError((abi,f,h,b,k,actual,expected))
        decisions.append(int(bool(actual)))
    for k in (-1,0,1,2,3):
        if call(0,0,0,1,k):
            raise ValueError('null dispatched')
    # Outside the C++ bool contract; record separately, never count as valid inputs.
    raw={hex(b):hex(call(OBJ,0,0xffffffff,b,-1)[1][2]) for b in (0x100,0x101)}
    return dict(so=sha(data),entry=hex(entry),cases=len(decisions),null_cases=5,
                creates=sum(decisions),decisions=sha(bytes(decisions)),noncanonical_register_probe=raw)


if __name__=='__main__':
    apk=Path(sys.argv[1]).read_bytes()
    if sha(apk)!=APK:
        raise ValueError('APK mismatch')
    with zipfile.ZipFile(io.BytesIO(apk)) as z:
        results={abi:probe(z.read('lib/'+abi+'/libyoyo.so'),abi)
                 for abi in ('armeabi-v7a','armeabi','x86','mips')}
    if len({r['decisions'] for r in results.values()})!=1:
        raise ValueError('ABI decision mismatch')
    print(json.dumps(dict(apk=APK,unicorn=u.__version__,results=results,
        scope='ensure only; flush and create observed, not executed',
        sources={n:sha(Path(__file__).with_name(n).read_bytes()) for n in ['ensure_cross.py','life_check.py','check.py']}),indent=2))
