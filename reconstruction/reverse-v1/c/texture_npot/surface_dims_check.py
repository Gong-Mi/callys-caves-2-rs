"""Pinned ARMv7 differential for GR_Surface_Get_Width/Height/Texture."""
import io,json,struct,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import arm_const as a
from png_meta_check import compile_c,emulator
from texture_info_check import pinned
from route_check import require
from surface_get_check import resolve as resolve_surfaces
from check import BASE,sha,STOP,STACK,OBJ

WIDTH,HEIGHT,TEXTURE=0x1714d4,0x171518,0x17155c
APP_SURFACE,APP_WIDTH,APP_HEIGHT=0x3f5110,0x3f510c,0x3f5108
BUCKETS,NODES,VALUES=OBJ+128,OBJ+512,OBJ+1536


def setup(vm, global_surfaces):
    def put(p,*words):vm.mem_write(p,struct.pack('<%dI'%len(words),*[x&0xffffffff for x in words]))
    def run(pc,key):
        vm.reg_write(a.UC_ARM_REG_R0,key&0xffffffff)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(pc,STOP,count=512)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return vm.reg_read(a.UC_ARM_REG_R0)
    return put,run


def fixture(vm,put,chain,mask,global_surfaces,app_id,app_w,app_h):
    put(BUCKETS, *([0,0]*(mask+1)))
    heads=[0]*(mask+1)
    by_key={}
    for n,(key,tex,width,height) in enumerate(chain):
        node=NODES+n*32; value=VALUES+n*32
        put(value,0,tex,width,height)
        put(node,0,heads[key&mask],key,value)
        heads[key&mask]=node;by_key[key]=(tex,width,height,value)
    for i,node in enumerate(heads):put(BUCKETS+i*8,node,0)
    put(global_surfaces,BUCKETS,mask,len(chain))
    put(APP_SURFACE,app_id);put(APP_WIDTH,app_w);put(APP_HEIGHT,app_h)
    return by_key


def vectors():
    # Include colliding keys, negative keys and duplicate bucket chains, with
    # distinct per-field sentinels so swapped or misbased reads cannot pass.
    return [(mask,chain,app_id,app_w,app_h) for mask,chain,app_id,app_w,app_h in [
        (7,[(1,101,111,121),(9,-202,212,222),(17,303,313,323)],9,901,902),
        (3,[(-1,-11,-111,-121),(3,33,333,343),(7,77,777,787)],99,991,992),
        (0,[(5,0,0,0)],5,51,52),
        (15,[(2,-1,0x80000001,0xffffffff),(18,0x12345678,0x87654321,0xabcdef01)],99,0x11111111,0x22222222),
        # Synthetic post-release surface fields as written by the separately
        # checked free path: texture id -1 and dimensions cleared to zero.
        (7,[(1,-1,0,0)],99,901,902),
    ]]


def oracle(so,address,cases):
    vm,_=emulator(so,[address,BUCKETS,NODES,VALUES,APP_SURFACE,APP_WIDTH,APP_HEIGHT])
    put,run=setup(vm,address);rows=[]
    for mask,chain,app_id,app_w,app_h in cases:
        by_key=fixture(vm,put,chain,mask,address,app_id,app_w,app_h)
        keys=[x[0] for x in chain]+[app_id,123456,-999]
        for key in keys:
            result=[run(WIDTH,key),run(HEIGHT,key),run(TEXTURE,key)]
            tex,w,h,_=by_key.get(key,(-1,-1,-1,0))
            if key==app_id: w,h=app_w,app_h
            require(result==[v&0xffffffff for v in (w,h,tex)],('getter contract',key,result))
            rows.append([mask,key,*result])
    return rows


def compiled(tmp,opt,address,cases,mutant=None):
    defs={'g_surfaces':address,'g_ApplicationSurface':APP_SURFACE,
          'g_ApplicationWidth':APP_WIDTH,'g_ApplicationHeight':APP_HEIGHT}
    elfdata=compile_c(tmp,'surface_get_width',['surface_get.c','surface_dims.c'],defs,opt,mutant)
    elf=ELFFile(io.BytesIO(elfdata));sym=elf.get_section_by_name('.symtab')
    entries=[sym.get_symbol_by_name(n)[0]['st_value'] for n in
             ('surface_get_width','surface_get_height','surface_get_texture')]
    vm,_=emulator(elfdata,[address,BUCKETS,NODES,VALUES,APP_SURFACE,APP_WIDTH,APP_HEIGHT])
    put,run=setup(vm,address);rows=[]
    for mask,chain,app_id,app_w,app_h in cases:
        fixture(vm,put,chain,mask,address,app_id,app_w,app_h)
        keys=[x[0] for x in chain]+[app_id,123456,-999]
        for key in keys: rows.append([mask,key,*[run(pc,key) for pc in entries]])
    return elfdata,rows


def main():
    so=pinned();address=resolve_surfaces(so);cases=vectors();ref=oracle(so,address,cases)
    controls={};builds={}
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        for opt in ('-O0','-O2'):
            elfdata,out=compiled(tmp,opt,address,cases)
            if out!=ref:
                first=next(((i,x,y) for i,(x,y) in enumerate(zip(ref,out)) if x!=y),None)
                raise ValueError((opt,'lengths',len(ref),len(out),'first',first))
            builds[opt]=sha(elfdata)
        for name,old,new in [('width_offset','surface->word8','surface->word12'),
                             ('height_offset','surface->word12','surface->word8'),
                             ('texture_offset','surface->texture_index','surface->word8'),
                             ('application_bypass','if (key==g_ApplicationSurface) return (int)g_ApplicationWidth;','if (0) return (int)g_ApplicationWidth;')]:
            _,out=compiled(tmp,'-O2',address,cases,('surface_dims.c',old,new))
            controls[name]=sum(x!=y for x,y in zip(ref,out))
            require(controls[name]>0,name)
    print(json.dumps(dict(so=sha(so),cases=len(ref),addresses=[hex(x) for x in (WIDTH,HEIGHT,TEXTURE)],
        builds=builds,controls=controls,trace=sha(json.dumps(ref).encode()),
        scope='ARMv7 synthetic buckets; same-instance release and getters tested by gr_free_check.py')))

if __name__=='__main__': main()
