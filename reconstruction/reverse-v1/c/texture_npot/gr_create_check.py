"""ARMv7 GR_Texture_Create: independent table and IEEE binary32 checks."""
import itertools,json,struct,tempfile
from pathlib import Path
from check import STOP,STACK,OBJ,sha
from route_check import require
from texture_info_check import pinned
from png_meta_check import compile_c,emulator,arm_word,u,a

ALLOC=0x173944
CREATE=0x182f3c
TABLE=OBJ+512
SLOT=OBJ+768
DATA=OBJ+1024
CASES=list(itertools.product([(1024,1024),(2048,2048),(1024,2048),(128,256),(13,7),(257,513),(65537,131075)],
                             [0,1],[0,1],[0,3]))


def machine(data,original,table):
    vm,start=emulator(data,[table,ALLOC,CREATE])
    def put(addr,*values):vm.mem_write(addr,struct.pack('<%dI'%len(values),*values))
    def word(addr):return struct.unpack('<I',vm.mem_read(addr,4))[0]
    events=[]
    def callback(cpu,pc,size,ctx):
        if pc==ALLOC:
            events.append('alloc');value=index
        else:
            r=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]
            events.append([r[0],r[1],r[3],word(cpu.reg_read(a.UC_ARM_REG_SP))])
            put(r[2],w,h,32,0,0,0,6)
            # Make a premature table lookup independently observable.
            put(table+4,TABLE);put(TABLE+4*index,SLOT)
            value=OBJ
        cpu.reg_write(a.UC_ARM_REG_R0,value)
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for pc in [ALLOC,CREATE]:vm.hook_add(u.UC_HOOK_CODE,callback,begin=pc,end=pc)
    w=h=index=0
    def run(case):
        nonlocal w,h,index
        (w,h),unused,mode,index=case
        events.clear();put(table+4,TABLE+64)
        for i in range(4):
            put(TABLE+64+i*4,SLOT+64);put(TABLE+i*4,SLOT+64)
        vm.mem_write(SLOT,b'\xa5'*96)
        for i,val in enumerate((DATA,731,unused,mode)):vm.reg_write(a.UC_ARM_REG_R0+i,val)
        vm.reg_write(a.UC_ARM_REG_LR,STOP);vm.reg_write(a.UC_ARM_REG_SP,STACK)
        vm.emu_start(0x173cdc if original else start,STOP,count=512)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return [vm.reg_read(a.UC_ARM_REG_R0),list(events),bytes(vm.mem_read(SLOT,96)).hex()]
    return run


def expected(c):
    (w,h),unused,mode,index=c
    record=bytearray(b'\xa5'*96)
    struct.pack_into('<IHHffB',record,0,OBJ,w&65535,h&65535,1/w,1/h,1)
    return [index,['alloc',[DATA,731,6,mode]],record.hex()]


def main():
    so=pinned()
    slot=(0x173d30+arm_word(so,0x173d6c))&0xffffffff
    from elftools.elf.elffile import ELFFile
    from cross import region
    import io
    table,=struct.unpack('<I',region(ELFFile(io.BytesIO(so)),slot,4))
    defs=dict(gr_table=table,alloc_slot=ALLOC,CreateTextureFromFile=CREATE)
    ref=list(map(expected,CASES));controls={}
    with tempfile.TemporaryDirectory() as td:
        def run(opt,mutant=None):
            data=so if opt=='original' else compile_c(Path(td),'gr_create',['gr_create.c'],defs,opt,mutant)
            fn=machine(data,opt=='original',table)
            return [fn(c) for c in CASES]
        for opt in ('original','-O0','-O2'):
            out=run(opt)
            for c,x,y in zip(CASES,ref,out):require(x==y,(opt,c,x,y))
        for name,old,new in [('bool','&info,6,mode','&info,6,unused'),('narrow','(float)info.width','(float)s->width'),('axis','(float)info.height','(float)info.width')]:
            out=run('-O2',('gr_create.c',old,new))
            controls[name]=sum(x!=y for x,y in zip(out,ref));require(controls[name],name)
    print(json.dumps(dict(so=sha(so),table=hex(table),cases=len(CASES),controls=controls,stream=sha(json.dumps(ref).encode()),scope='synthetic table and creation callbacks; wide dimensions are ABI controls')))


if __name__=='__main__':main()
