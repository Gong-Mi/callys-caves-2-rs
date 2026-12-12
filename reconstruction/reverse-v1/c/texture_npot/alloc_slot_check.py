"""ARMv7 AllocTexture with moving table, including GR activation on return."""
import itertools,io,json,struct,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import BASE,OBJ,STACK,STOP,sha
from route_check import require
from texture_info_check import pinned
from png_meta_check import compile_c,emulator

NUM,TABLE=0x48ffe8,0x48ffec
RESIZE,ALLOC,FILE=0x27d068,0x27ce78,0x182f3c
OLD,NEW,SLOTS=OBJ+128,OBJ+256,OBJ+512
TAG=b'jni/../jni/yoyo/../../../Files/Graphics/Graphics_Texture.cpp\0'
DEFS=dict(tex_numb=NUM,gr_table=TABLE,resize_slots=RESIZE,allocate_slot=ALLOC,CreateTextureFromFile=FILE)
CASES=[(bits,move) for n in range(6) for bits in itertools.product([0,1,255],repeat=n) for move in ([False,True] if all(bits) else [False])]


def machine(data,original,linked):
    vm,entry=emulator(data,[NUM,TABLE,RESIZE,ALLOC,FILE])
    if original:entry=0x173cdc if linked else 0x173944
    def put(p,*v):vm.mem_write(p,struct.pack('<%dI'%len(v),*v))
    def word(p):return struct.unpack('<I',vm.mem_read(p,4))[0]
    events=[]
    def observer(cpu,pc,size,ctx):
        r=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]
        ret=0
        if pc==RESIZE:
            require(r[:2]==[TABLE+4,4*(n+1)] and r[3]==72,'resize args')
            require(bytes(cpu.mem_read(r[2],len(TAG)))==TAG,'resize tag')
            events.append(('resize',word(NUM),word(TABLE)))
            if move:
                if n: vm.mem_write(NEW,bytes(vm.mem_read(OLD,n*4)))
                put(TABLE+4,NEW)
            else:put(TABLE+4,OLD)
        elif pc==ALLOC:
            require(r[0]==20 and r[2:]==[77,1],'slot allocation args')
            require(bytes(cpu.mem_read(r[1],len(TAG)))==TAG,'slot tag')
            events.append(('alloc',word(NUM),word(TABLE)))
            ret=SLOTS+32*n
        else:
            require(r[0:2]==[OBJ,43] and r[3]==6 and word(cpu.reg_read(a.UC_ARM_REG_SP))==1,'file args')
            events.append(('file',word(NUM),word(TABLE)))
            put(r[2],13,7,32,0,0,0,6);ret=OBJ+64
        cpu.reg_write(a.UC_ARM_REG_R0,ret)
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for pc in (RESIZE,ALLOC,FILE):vm.hook_add(u.UC_HOOK_CODE,observer,begin=pc,end=pc)
    n=0;move=False
    def run(case):
        nonlocal n,move
        bits,move=case;n=len(bits);events.clear()
        vm.mem_write(OLD,b'\xa5'*256); vm.mem_write(SLOTS,b'\x00'*256)
        put(NUM,n,n,OLD if n else 0)
        for i,b in enumerate(bits):
            put(OLD+4*i,SLOTS+i*32);vm.mem_write(SLOTS+i*32+16,bytes([b]))
        for i,v in enumerate([OBJ,43,0,1]):vm.reg_write(a.UC_ARM_REG_R0+i,v)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(entry,STOP,count=2048)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return [vm.reg_read(a.UC_ARM_REG_R0),list(events),word(NUM),word(TABLE),word(TABLE+4),
                bytes(vm.mem_read(OLD,256)).hex(),bytes(vm.mem_read(SLOTS,256)).hex()]
    return run


def expected(case,linked):
    bits,move=case;n=len(bits);grow=all(bits);index=n if grow else bits.index(0)
    total=n+int(grow);base=NEW if move else OLD
    slots=bytearray(256);tables=bytearray(b'\xa5'*256)
    for i,b in enumerate(bits):
        slots[i*32+16]=b
        struct.pack_into('<I',tables,4*i,SLOTS+i*32)
    for i in range(total):struct.pack_into('<I',tables,base-OLD+4*i,SLOTS+32*i)
    events=[('resize',n,n),('alloc',total,total)] if grow else []
    if linked:
        events.append(('file',total,total))
        struct.pack_into('<IHHffB',slots,index*32,OBJ+64,13,7,1/13,1/7,1)
    return [index,events,total,total,base,tables.hex(),slots.hex()]


def main():
    so=pinned();elf=ELFFile(io.BytesIO(so))
    for name,va in [('_Z12AllocTexturev',0x173944),('tex_numb',NUM),('tex_textures',TABLE)]:
        sym,=elf.get_section_by_name('.dynsym').get_symbol_by_name(name)
        require(sym['st_value']==va,name)
    summary={}
    with tempfile.TemporaryDirectory() as td:
        for linked in (False,True):
            units=['alloc_slot.c']+(['gr_create.c'] if linked else [])
            entry='gr_create' if linked else 'alloc_slot'
            ref=[expected(c,linked) for c in CASES]
            for opt in ('original','-O0','-O2'):
                data=so if opt=='original' else compile_c(Path(td),entry,units,DEFS,opt)
                fn=machine(data,opt=='original',linked)
                for c,want in zip(CASES,ref):
                    got=fn(c)
                    if got!=want:raise ValueError((linked,opt,c,got[:5],want[:5]))
            summary[entry]=dict(cases=len(ref),stream=sha(json.dumps(ref).encode()))
        controls={}
        for label,old,new in [('index','return before;','return after+1;'),('active','!gr_table.slots[i]->active','gr_table.slots[i]->active!=1')]:
            data=compile_c(Path(td),'alloc_slot',['alloc_slot.c'],DEFS,'-O2',('alloc_slot.c',old,new))
            fn=machine(data,False,False)
            controls[label]=sum(fn(c)!=expected(c,False) for c in CASES)
            require(controls[label],label)
    print(json.dumps(dict(so=sha(so),summary=summary,controls=controls,scope='ARMv7 synthetic valid slots; memory manager and file registration observed')))


if __name__=='__main__':main()
