"""ARMv7 GR -> creation -> dispatch -> PNG metadata in one guest call.
No internal entry is stubbed. Allocations, libpng and jump status are fixtures.
"""
import io, json, struct, tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import BASE, OBJ, STACK, STOP, sha
from route_check import require
from texture_info_check import pinned, head_address
from png_meta_check import compile_c, emulator, arm_word, STUB, SITES
from cross import region

from alloc_slot_check import NUM,RESIZE,ALLOC as SLOT_NEW
UNITS=['gr_create.c','file_create.c','texture_info.c','png_meta.c','alloc_slot.c']
NAMES=['gr_create','CreateTextureFromFile','set_texture_info','get_texture_info','alloc_slot']
ORIG=[0x173cdc,0x182f3c,0x182e7c,0x189968,0x173944]
NEW=0x27c524
TABLE,DATA=OBJ+256,OBJ+512
DIMS=[(1024,1024),(2048,2048),(1024,2048),(128,256),(13,7),(257,513)]


def entries(data,original):
    if original: return ORIG
    elf=ELFFile(io.BytesIO(data));table=elf.get_section_by_name('.symtab')
    result=[]
    for name in NAMES:
        symbol,=table.get_symbol_by_name(name)
        require(isinstance(symbol['st_shndx'],int) and symbol['st_size']>0,name)
        require(elf.get_section(symbol['st_shndx'])['sh_flags']&4,'non-code symbol')
        result.append(symbol['st_value'])
    require(len(set(result))==len(UNITS) and result[0]==elf['e_entry'],'internal binding')
    return result


def run(data,original,head,table,callback):
    vm,_=emulator(data,[head,table,NUM,RESIZE,SLOT_NEW,NEW]);internal=entries(data,original)
    def put(p,*v): vm.mem_write(p,struct.pack('<%dI'%len(v),*v))
    def get(p): return struct.unpack('<I',vm.mem_read(p,4))[0]
    def block(p,n): return bytes(vm.mem_read(p,n))
    put(head,0);put(NUM,0);put(table,0,0)
    if original: put(0x3f0104,0x801000)
    sites=dict(SITES if original else STUB)
    sites.update({RESIZE:'resize',SLOT_NEW:'new_slot',NEW:'texture_alloc'})
    trace=[]; rows=[]; saved=[]
    def observe(cpu,pc,size,ctx):
        sp=cpu.reg_read(a.UC_ARM_REG_SP)
        v=[cpu.reg_read(a.UC_ARM_REG_R0+j) for j in range(4)]
        if pc in internal:
            name=NAMES[internal.index(pc)]
            trace.append(name)
            if pc==internal[1]:
                require(v[:2]==[ptr,length] and v[3]==6 and get(sp)==mode,'file args')
                saved.append(v[2])
            if pc in internal[2:4]:
                require(v[0]==obj and get(head)==obj,'publication')
                trace.append(block(obj,56).hex())
            return
        name=sites[pc];trace.append(name);rv=0
        if name=='resize':
            require(v[:2]==[table+4,4*(index+1)] and get(NUM)==index,'resize')
            put(table+4,TABLE)
        elif name=='new_slot':
            require(v[0]==20 and get(NUM)==get(table)==index+1,'new slot')
            rv=slot
        elif name=='texture_alloc':
            require(v[0]==56,'allocation size');rv=obj
        elif name=='sig': require(v[:3]==[ptr,0,8],'signature')
        elif name=='reader':
            require(block(v[0],7)==b'1.4.19\0' and v[1:]==[0,0,0],'reader');rv=101
        elif name=='info_new':
            require(v[0]==101,'info owner');rv=101+trace.count(name)
        elif name=='jump_buf':
            require(v[:3]==[101,0x801000,256],'jump setup');rv=104
        elif name=='jump_status': require(v[0]==104,'jump buffer')
        elif name=='install':
            require([v[0],get(v[1]),get(v[1]+4),v[2]]==[101,obj,ptr+8,callback],'cursor')
        elif name=='consumed':require(v[:2]==[101,8],'signature length')
        elif name=='read_header':require(v[:2]==[101,102],'info pointer')
        elif name=='ihdr':
            require(v[:2]==[101,102] and [get(sp+i) for i in (8,12,16)]==[0,0,0],'IHDR')
            put(v[2],w);put(v[3],h);put(get(sp),8);put(get(sp+4),6);rv=1
        else: raise ValueError(name)
        cpu.reg_write(a.UC_ARM_REG_R0,rv)
        cpu.reg_write(a.UC_ARM_REG_PC,pc+4 if original and pc in SITES else cpu.reg_read(a.UC_ARM_REG_LR))
    for pc in [*internal,*sites]:vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc)
    previous=0
    for i,(w,h) in enumerate(DIMS):
        index=i;mode=i&1;ptr=DATA+64*i;length=64
        obj=OBJ+1024+64*i;slot=OBJ+2048+32*index
        trace.clear();saved.clear();put(TABLE+4*index,0)
        vm.mem_write(slot,b'\xa5'*32);vm.mem_write(obj,b'\xa5'*64)
        vm.mem_write(ptr,b'\x89PNG\r\n\x1a\n'+struct.pack('>I4sII',13,b'IHDR',w,h)+bytes(40))
        vm.mem_write(STACK-512,b'\xa5'*512)
        for j,value in enumerate([ptr,length,1-mode,mode]):vm.reg_write(a.UC_ARM_REG_R0+j,value)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(internal[0],STOP,count=2048)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        require(vm.reg_read(a.UC_ARM_REG_R0)==index and get(head)==obj,'slot result')
        require([v for v in trace if v in NAMES]==[NAMES[0],NAMES[4],*NAMES[1:4]],'chain not reached')
        require(trace.count('resize')==trace.count('new_slot')==1,'growth')
        require(len(saved)==1 and trace.count('ihdr')==1,'metadata calls')
        rows.append([trace.copy(),block(obj,64).hex(),block(slot,32).hex(),block(saved[0],28).hex()])
        previous=obj
    for i,(w,h) in enumerate(DIMS):
        index=i; obj=OBJ+1024+64*i;slot=OBJ+2048+32*index
        # Validate retained objects and table entries after all registrations.
        require(get(TABLE+4*index)==slot and block(slot,32).hex()==rows[i][2],'retained slot')
        require(block(obj,64).hex()==rows[i][1],'retained object')
    return rows


def main():
    so=pinned();head=head_address(so)
    va=(0x173d30+arm_word(so,0x173d6c))&0xffffffff
    table,=struct.unpack('<I',region(ELFFile(io.BytesIO(so)),va,4))
    callback=(0x189a88+arm_word(so,0x189b38))&0xffffffff
    defs={name:pc for pc,name in STUB.items()}
    defs.update(gr_table=table,texture_list_head=head,tex_numb=NUM,resize_slots=RESIZE,
                allocate_slot=SLOT_NEW,texture_alloc=NEW,
                jump_out=0x801000,read_bytes=callback)
    require(not set(NAMES).intersection(defs),'internal override')
    ref=run(so,True,head,table,callback)
    for i,((w,h),row) in enumerate(zip(DIMS,ref)):
        obj=OBJ+1024+64*i
        words=[6,w,h,0,0 if i&1 else 2]+[0xffffffff]*4+[0,0,DATA+64*i,64,obj-64 if i else 0]
        require(bytes.fromhex(row[1])==struct.pack('<14I',*words)+b'\xa5'*8,'texture fields')
        require(bytes.fromhex(row[2])==struct.pack('<IHHffB',obj,w,h,1/w,1/h,1)+b'\xa5'*15,'slot bits')
        require(bytes.fromhex(row[3])==struct.pack('<7I',w,h,32,0,0xa5a5a5a5,0xa5a5a5a5,6),'ImageInfo')
    controls={};runs={}
    with tempfile.TemporaryDirectory() as d:
        def check(opt,mutant=None):
            binary=compile_c(Path(d),'gr_create',UNITS,defs,opt,mutant)
            return run(binary,False,head,table,callback),sha(binary)
        for opt in ('-O0','-O2'):
            rows,digest=check(opt)
            if rows!=ref:
                i=next(i for i,r in enumerate(rows) if r!=ref[i]);raise ValueError((i,ref[i],rows[i]))
            runs[opt]=digest
        for tag,mutation in [('chain',('file_create.c','t->previous=previous;','t->previous=0;')),
                            ('dimensions',('png_meta.c','t->height=h;','t->height=w;')),
                            ('reciprocal',('gr_create.c','(float)info.height','(float)info.width'))]:
            bad,_=check('-O2',mutation);controls[tag]=sum(l!=r for l,r in zip(bad,ref))
            require(controls[tag],tag)
    print(json.dumps(dict(so=sha(so),cases=len(ref),runs=runs,trace=sha(json.dumps(ref).encode()),controls=controls,
        sources={n:sha((BASE/n).read_bytes()) for n in UNITS+['file_create.h','gr_table.h','alloc_slot_check.py','meta_chain_check.py','png_meta_check.py','texture_info_check.py','cross.py','check.py','route_check.py']},
        scope='ARMv7 five real function bodies, controlled memory manager and libpng success, six sequential registrations'),indent=2))


if __name__=='__main__':main()
