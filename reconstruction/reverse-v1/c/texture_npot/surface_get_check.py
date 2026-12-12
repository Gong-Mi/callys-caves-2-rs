"""ARMv7 surface lookup differential. Normal synthetic buckets including collisions."""
import io,json,struct,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import arm_const as a
from png_meta_check import compile_c,emulator,arm_word
from texture_info_check import pinned
from route_check import require
from check import BASE,sha,STOP,STACK,OBJ
from cross import region

GET,EXISTS=0x170f48,0x1714c0
BUCKETS,NODES,VALUES=OBJ+128,OBJ+512,OBJ+1536


def resolve(so):
    elf=ELFFile(io.BytesIO(so))
    table=elf.get_section_by_name('.dynsym')
    for name,va,size in [('_Z14GR_Surface_Geti',GET,80),('_Z17GR_Surface_Existsi',EXISTS,20),('g_surfaces',0x48ffb0,12)]:
        symbol,=table.get_symbol_by_name(name)
        require((symbol['st_value'],symbol['st_size'])==(va,size),name)
    require(arm_word(so,GET)==0xe59f3044 and arm_word(so,GET+4)==0xe79f3003,'GOT load')
    pool=GET+8+0x44
    slot=(GET+4+8+arm_word(so,pool))&0xffffffff
    address,=struct.unpack('<I',region(elf,slot,4))
    require(address==0x48ffb0,'g_surfaces binding')
    return address


def test(data,original,address):
    vm,_=emulator(data,[address])
    entries=[GET,EXISTS]
    if not original:
        table=ELFFile(io.BytesIO(data)).get_section_by_name('.symtab')
        entries=[table.get_symbol_by_name(n)[0]['st_value'] for n in ('surface_get','surface_exists')]
    def put(p,*words):vm.mem_write(p,struct.pack('<%dI'%len(words),*words))
    def call(pc,key):
        vm.reg_write(a.UC_ARM_REG_R0,key&0xffffffff)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(pc,STOP,count=512)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return vm.reg_read(a.UC_ARM_REG_R0)
    rows=[]
    for mask in (0,1,3,7,15):
        for chain in ([],[1],[1,17,33,49],[49,33,17,1],[2,3,7,18,19,23,34],[-1,15,31]):
            heads=[0]*(mask+1);mapping={}
            vm.mem_write(BUCKETS,bytes(2048))
            for i,key in enumerate(chain):
                bucket=key&mask;node=NODES+32*i;value=VALUES+32*i
                if key==33:value=0
                mapping[key]=value
                put(node,0,heads[bucket],key&0xffffffff,value);heads[bucket]=node
            for i,node in enumerate(heads):put(BUCKETS+8*i,node,0)
            put(address,BUCKETS,mask,len(chain))
            before=(bytes(vm.mem_read(address,12)),bytes(vm.mem_read(BUCKETS,2048)))
            for key in [-1,0,1,2,3,7,15,17,18,19,23,31,33,34,49,65]:
                pair=[call(pc,key) for pc in entries]
                if original:
                    value=mapping.get(key,0)
                    require(pair==[value,int(bool(value))],(mask,chain,key,pair))
                rows.append(pair)
            require(before==(bytes(vm.mem_read(address,12)),bytes(vm.mem_read(BUCKETS,2048))),'lookup wrote state')
    return rows


def main():
    so=pinned();address=resolve(so);ref=test(so,True,address)
    controls={};runs={}
    with tempfile.TemporaryDirectory() as td:
        def build(opt,mutant=None):
            return compile_c(Path(td),'surface_get',['surface_get.c'],dict(g_surfaces=address),opt,mutant)
        for opt in ('-O0','-O2'):
            data=build(opt);out=test(data,False,address)
            require(out==ref,opt);runs[opt]=sha(data)
        for name,old,new in [('head_only','node=node->next','node=0'),('masked_key','node->key==key','((uint32_t)node->key & g_surfaces.mask)==index'),('signed','uint32_t index=', 'if(key<0) return 0; uint32_t index=')]:
            out=test(build('-O2',('surface_get.c',old,new)),False,address)
            controls[name]=sum(x!=y for x,y in zip(ref,out));require(controls[name],name)
    print(json.dumps(dict(so=sha(so),cases=len(ref),runs=runs,trace=sha(json.dumps(ref).encode()),controls=controls,
        scope='Synthetic surface table. Negative key and null payload are instruction-level controls, not live game claims.',
        sources={f:sha((BASE/f).read_bytes()) for f in ['surface_get.h','surface_get.c','surface_get_check.py','gr_free.c','gr_free_check.py']})))


if __name__=='__main__':main()
