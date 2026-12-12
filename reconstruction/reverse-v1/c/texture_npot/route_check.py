"""Pinned ARMv7 partial paths: GL query, real sizing prefix, simulated creation outcome."""
import io, json, struct, sys, zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from check import APK, BASE, sha, u, a, STACK, STOP
from size_cross import reference


def pages(raw):
    pos = 8
    while pos + 8 <= len(raw):
        tag, size = struct.unpack_from('<4sI', raw, pos)
        pos += 8
        if tag == b'TXTR':
            break
        pos += size
    else:
        raise ValueError('no TXTR')
    n, = struct.unpack_from('<I', raw, pos)
    out = []
    for entry in struct.unpack_from('<%dI' % n, raw, pos+4):
        ptr, = struct.unpack_from('<I', raw, entry+4)
        if raw[ptr:ptr+8] != b'\x89PNG\r\n\x1a\n' or raw[ptr+12:ptr+16] != b'IHDR':
            raise ValueError('not PNG')
        out.append(struct.unpack_from('>II', raw, ptr+16))
    if not out:
        raise ValueError('empty texture set')
    return out


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def run(apk):
    require(sha(apk)==APK,'APK mismatch')
    with zipfile.ZipFile(io.BytesIO(apk)) as z:
        img = z.read('lib/armeabi-v7a/libyoyo.so')
        textures = pages(z.read('assets/game.droid'))
    elf = ELFFile(io.BytesIO(img))
    dyn = elf.get_section_by_name('.dynsym')
    def symbol(name):
        sym, = dyn.get_symbol_by_name(name)
        return sym['st_value']
    vm = u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    for seg in elf.iter_segments():
        if seg['p_type']=='PT_LOAD':
            va = seg['p_vaddr']
            lo = va & ~4095
            vm.mem_map(lo,(va-lo+seg['p_memsz']+4095)&~4095)
            vm.mem_write(va,seg.data())
    info, obj, pixels, query = 0x2200100,0x2200200,0x2200300,0x2200400
    vm.mem_map(STACK-2048,4096)
    vm.mem_map(STOP,4096)
    vm.mem_map(0x2200000,4096)
    def get(addr):
        return struct.unpack('<I',vm.mem_read(addr,4))[0]
    def put(addr,value):
        vm.mem_write(addr,struct.pack('<I',value))
    def regs():
        return [vm.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]
    def until(start,end):
        # A previous leg may have translated through the next leg's stop PC.
        vm.ctl_flush_tb()
        try:
            vm.emu_start(start,end,count=2048)
        except u.UcError as exc:
            raise ValueError((hex(start),hex(end),hex(vm.reg_read(a.UC_ARM_REG_PC)))) from exc
        require(vm.reg_read(a.UC_ARM_REG_PC)==end,('unexpected PC',hex(vm.reg_read(a.UC_ARM_REG_PC))))
    cap = symbol('MAX_TEXTURE_SIZE')
    flag = symbol('g_SupportNPOT')
    gl = symbol('FuncPtr_glGetIntegerv')
    got = get(0x17d9dc)+0x17d46c
    slots = [(got+get(0x17d9f4))&0xffffffff,(got+get(0x17d9f8))&0xffffffff,
             (0x1831cc+get(0x18323c))&0xffffffff,
             (0x1826c4+get(0x182888)+get(0x18288c))&0xffffffff]
    targets = [get(s) for s in slots]
    print('slots',list(map(hex,slots)),'targets',list(map(hex,targets)),file=sys.stderr)
    require(targets==[gl,cap,flag,flag], 'unexpected global binding')
    require(get(cap)==2048,'unexpected initial limit')
    put(gl,query)
    vm.reg_write(a.UC_ARM_REG_R4,got)
    until(0x17d4e0,query)
    require(regs()[:2]==[0xd33,cap] and vm.reg_read(a.UC_ARM_REG_LR)==0x17d4fc, 'GL query arguments')
    results=[]
    copy_calls=[]
    vm.hook_add(u.UC_HOOK_CODE, lambda cpu,pc,size,ctx: copy_calls.append(pc),
                begin=0x18322c,end=0x18322c)
    for limit in [512,1000,2048,4096]:
        put(cap,limit)
        for support in [0,1]:
            vm.mem_write(flag,bytes([support]))
            for w,h in textures+[(513,257),(2049,1)]:
                for success in [False,True]:
                    vm.mem_write(info,b'\xa5'*32)
                    vm.reg_write(a.UC_ARM_REG_SP,STACK)
                    vm.reg_write(a.UC_ARM_REG_LR,STOP)
                    for i,v in enumerate([pixels,w,h,info]):
                        vm.reg_write(a.UC_ARM_REG_R0+i,v)
                    until(0x183188,0x18269c)
                    require(regs()==[w,h,0,0] and get(vm.reg_read(a.UC_ARM_REG_SP))==6,'CreateTexture ABI')
                    expected=[w,h] if support else [reference(limit,w),reference(limit,h)]
                    require([get(info),get(info+4)]==expected,'ImageInfo sizes')
                    saved=vm.context_save()
                    until(0x18269c,0x27c524)
                    require(regs()[0]==56,'texture allocation size')
                    vm.reg_write(a.UC_ARM_REG_R0,obj)
                    until(0x182704,0x182730)
                    require([get(obj+4),get(obj+8)]==expected,'Texture sizes')
                    vm.context_restore(saved)
                    vm.reg_write(a.UC_ARM_REG_R0,obj if success else 0)
                    if success:
                        until(0x183214,0x183000)
                        require(regs()==[obj,0,w,h] and get(vm.reg_read(a.UC_ARM_REG_SP))==pixels,'CopySurface ABI')
                        vm.reg_write(a.UC_ARM_REG_R0,0)
                        until(0x183230,STOP)
                    else:
                        until(0x183214,STOP)
                    require(regs()[0]==(obj if success else 0) and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
                    require(len(copy_calls)==int(success),'copy call count')
                    copy_calls.clear()
                    results.append([limit,support,w,h,*expected,success])
    return dict(apk=APK,so=sha(img),pages=textures,slots=list(map(hex,slots)),targets=list(map(hex,targets)),
                query=[hex(0xd33),hex(cap)],cases=len(results),rows=results,
                scope='Partial ARMv7 paths only. Synthetic GL result, allocation, creation outcome and CopySurface return.',
                harness=sha(Path(__file__).read_bytes()))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).read_bytes())))
