"""ARMv7 CreateTextureFromFile through PNG header dispatch. No pixel decoder."""
import io, json, struct, sys, zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from check import APK, sha, u, a, STOP, STACK
from route_check import require, pages


def run(raw):
    require(sha(raw)==APK,'wrong APK')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        game=z.read('assets/game.droid')
        image=z.read('lib/armeabi-v7a/libyoyo.so')
    pos=8
    while game[pos:pos+4]!=b'TXTR':
        pos+=8+struct.unpack_from('<I',game,pos+4)[0]
    dims=pages(game)
    end=pos+8+struct.unpack_from('<I',game,pos+4)[0]
    entries=struct.unpack_from('<%dI'%len(dims),game,pos+12)
    records=[struct.unpack_from('<II',game,e) for e in entries]
    vm=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    for seg in ELFFile(io.BytesIO(image)).iter_segments():
        if seg['p_type']=='PT_LOAD':
            va=seg['p_vaddr']
            lo=va & ~4095
            vm.mem_map(lo,(va-lo+seg['p_memsz']+4095)&~4095)
            vm.mem_write(va,seg.data())
    vm.mem_map(STOP,4096)
    vm.mem_map(STACK-2048,4096)
    vm.mem_map(0x2200000,0x10000)
    base=0x3000000
    vm.mem_map(base,(len(game)+4095)&~4095)
    vm.mem_write(base,game)
    def word(p):
        return struct.unpack('<I',vm.mem_read(p,4))[0]
    def put(p,n):
        vm.mem_write(p,struct.pack('<I',n))
    def reg(i):
        return vm.reg_read(a.UC_ARM_REG_R0+i)
    head=word(0x182f70+word(0x182ffc))
    put(head,0)
    previous=0
    result=[]
    # Intercept only named external calls. All unlisted calls fail closed.
    calls={0x182f58:'new',0x189980:'signature',0x1899a8:'reader',0x1899b8:'info',
           0x1899cc:'end_info',0x1899f0:'jump_buffer',0x1899f4:'setjmp',
           0x189a94:'read_fn',0x189aa0:'sig_bytes',0x189aac:'read_info',0x189adc:'IHDR'}
    def step(cpu,pc,size,ctx):
        require(0x182f3c<=pc<0x182ffc or 0x182e7c<=pc<=0x182f00 or
                0x189968<=pc<0x189b20,('unexpected path',hex(pc)))
        if pc not in calls:
            return
        label=calls[pc]
        trace.append(label)
        ret=0
        if label=='new':
            require(reg(0)==56,'allocation')
            ret=obj
        elif label=='signature':
            require([reg(i) for i in range(3)]==[pointer,0,8],'signature ABI')
            require(bytes(vm.mem_read(pointer,8))==b'\x89PNG\r\n\x1a\n','PNG signature')
        elif label in ('reader','info','end_info','jump_buffer'):
            ret=0x2208000+len(trace)*256
        elif label=='read_fn':
            require(word(reg(1))==obj and word(reg(1)+4)==pointer+8,'read cursor')
        elif label=='sig_bytes':
            require(reg(1)==8,'consumed signature')
        elif label=='IHDR':
            width,height=struct.unpack('>II',vm.mem_read(pointer+16,8))
            put(reg(2),width)
            put(reg(3),height)
            ret=1
        vm.reg_write(a.UC_ARM_REG_R0,ret)
        vm.reg_write(a.UC_ARM_REG_LR,pc+4)
        vm.reg_write(a.UC_ARM_REG_PC,pc+4)
    vm.hook_add(u.UC_HOOK_CODE,step)
    for i,(flags,offset) in enumerate(records):
        span=(records[i+1][1] if i+1<len(records) else end)-offset
        pointer=base+offset
        for mode in (flags&1,1-(flags&1)):
            obj=0x2200100+len(result)*256
            info=obj+80
            vm.mem_write(obj,b'\xa5'*128)
            trace=[]
            for j,value in enumerate([pointer,span,info,6]):
                vm.reg_write(a.UC_ARM_REG_R0+j,value)
            vm.reg_write(a.UC_ARM_REG_SP,STACK)
            vm.reg_write(a.UC_ARM_REG_LR,STOP)
            put(STACK,mode)
            vm.emu_start(0x182f3c,STOP,count=500)
            require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and reg(0)==obj and
                    vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
            require(trace==list(calls.values()),trace)
            w,h=dims[i]
            fields=list(struct.unpack('<14I',vm.mem_read(obj,56)))
            require(fields==[6,w,h,0,0 if mode else 2]+[0xffffffff]*4+
                    [0,0,pointer,span,previous],fields)
            require(word(head)==obj,'list head')
            require(list(struct.unpack('<7I',vm.mem_read(info,28)))==
                    [w,h,32,0,0xa5a5a5a5,0xa5a5a5a5,6],'image info')
            result.append(dict(page=i,record_flags=flags,mode=mode,dimensions=[w,h],
                               texture_flags=fields[4],span_fixture=span))
            previous=obj
    return dict(apk=APK,so=sha(image),source=sha(Path(__file__).read_bytes()),
                scope='CreateTextureFromFile entry, synthetic allocation and libpng success; spans are fixture inputs, not asserted loader lengths',
                hook_order=list(calls.values()),rows=result)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).read_bytes()),indent=2))
