"""ARMv7 resize wrapper and real Free_Only -> getters, Create observed."""
import itertools,json,struct,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import io
import unicorn as u
from unicorn import arm_const as a
from png_meta_check import compile_c,emulator
from texture_info_check import pinned
from check import BASE,sha,STOP,STACK,OBJ
from route_check import require
from gr_free_check import globals_for,EXT,NUM,TABLE,RESIZE,ALLOC
from surface_get_check import resolve

ENTRY,FREE,CREATE=0x171b68,0x171ae4,0x170f98
GETTERS=dict(surface_get_width=0x1714d4,surface_get_height=0x171518,
             surface_get_texture=0x17155c,surface_exists=0x1714c0)
RETURNS=(-2147483648,-1,0,1,17,2147483647)
CASES=list(itertools.product((0,1,17),(13,1024),(7,2048),(0,1),RETURNS))
CHAIN=list(itertools.product((False,True),(False,True),(-1,0,17)))


def run(data,original,defs,g,linked):
    vm,start=emulator(data,[*defs.values(),FREE,CREATE])
    if original:start=ENTRY
    getters=GETTERS
    if linked and not original:
        symbols=ELFFile(io.BytesIO(data)).get_section_by_name('.symtab')
        getters={k:symbols.get_symbol_by_name(k)[0]['st_value'] for k in GETTERS}
    def put(addr,*words):vm.mem_write(addr,struct.pack('<%dI'%len(words),*[x&0xffffffff for x in words]))
    def call(pc,*args):
        for i,v in enumerate(args):vm.reg_write(a.UC_ARM_REG_R0+i,v&0xffffffff)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(pc,STOP,count=1024)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return vm.reg_read(a.UC_ARM_REG_R0)
    def visible():return [call(pc,17) for pc in getters.values()]
    surf,buckets,node,slots,slot,tex=[OBJ+128*i for i in range(1,7)]
    def observer(cpu,pc,size,name):
        v=[cpu.reg_read(a.UC_ARM_REG_R0+j) for j in range(3)]
        rv=0
        if pc==FREE:
            events.append(['free',v[0]]);rv=freed
        elif pc==CREATE:
            events.append(['create',*v]);rv=created
            if linked:
                require(bytes(cpu.mem_read(surf+4,12))==struct.pack('<III',0xffffffff,0,0),'not released before Create')
                require(cpu.mem_read(slot+16,1)==b'\0','slot still active')
        elif name=='FreeTexture':events.append([name,v[0]])
        else:events.append([name])
        cpu.reg_write(a.UC_ARM_REG_R0,rv&0xffffffff)
        # Both arms intercept callee entry, not the branch instruction.
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    hooks={CREATE:'create'}
    if linked:hooks.update({v:k for k,v in EXT.items() if k!='surface_get'})
    else:hooks[FREE]='free'
    for addr,name in hooks.items():vm.hook_add(u.UC_HOOK_CODE,observer,begin=addr,end=addr,user_data=name)
    rows=[]
    if not linked:
        for s,w,h,freed,created in CASES:
            events=[];rv=call(start,s,w,h)
            rows.append([rv,events])
        return rows
    for present,app,created in CHAIN:
        put(defs['g_surfaces'],buckets,7,int(present));put(buckets+8,node if present else 0,0)
        put(node,0,0,17,surf);put(surf,19,0,23,29)
        put(NUM,1);put(TABLE,1,slots);put(slots,slot);put(slot,tex,0,0,0,1)
        put(g['targets'],90,91,92,93);put(g['current_index'],17 if app else 99)
        put(g['flag_a'],7);put(g['flag_b'],8)
        events=[];before=visible();rv=call(start,17,13,7);after=visible()
        rows.append([rv,events,before,after])
    return rows


def main():
    so=pinned();g=globals_for(so);results={}
    for linked in (False,True):
        defs={'surface_create':CREATE};units=['surface_resize.c']
        if linked:
            units+=['gr_free.c','surface_get.c','surface_dims.c']
            defs.update({k:v for k,v in EXT.items() if k!='surface_get'})
            defs.update(tex_numb=NUM,gr_table=TABLE,g_surfaces=resolve(so),currenttargets=g['targets'],
                        g_ApplicationSurface=g['current_index'],g_ApplicationWidth=g['flag_a'],g_ApplicationHeight=g['flag_b'])
        else:defs['gr_texture_free_only']=FREE
        ref=run(so,True,defs,g,linked)
        for spec,row in zip(CHAIN if linked else CASES,ref,strict=True):
            if len(spec)==3:
                present,app,c=spec;missing=0xffffffff
                events: list[list[str | int]]=[['Graphics_Flush']]
                if present:events.extend([['FreeTexture',OBJ+768],['create',13,7,17]])
                before=([7,8] if app else ([23,29] if present else [missing,missing]))+[0 if present else missing,int(present)]
                after=(([1,1] if app else [0,0])+[missing,1]) if present else before
                want=[int(present and c>=0),events,before,after]
            else:
                s,w,h,f,c=spec
                want=[int(f and c>=0),[['free',s]]+([['create',w,h,s]] if f else [])]
            require(row==want,(spec,row,want))
        builds={};controls={}
        with tempfile.TemporaryDirectory() as td:
            def test(opt,mutant=None):
                data=compile_c(Path(td),'surface_resize',units,defs,opt,mutant)
                return run(data,False,defs,g,linked),sha(data)
            for opt in ('-O0','-O2'):
                out,builds[opt]=test(opt);require(out==ref,(linked,opt))
            if not linked:
                for name,old,new in [('order','surface_create(width, height, surface)','surface_create(height, surface, width)'),
                                     ('free','if (!gr_texture_free_only','if (gr_texture_free_only'),
                                     ('sign','created >= 0','created < 0'),('zero','created >= 0','created > 0')]:
                    out,_=test('-O2',('surface_resize.c',old,new))
                    controls[name]=sum(x!=y for x,y in zip(out,ref,strict=True));require(controls[name],name)
        results['linked' if linked else 'unit']=dict(cases=len(ref),builds=builds,controls=controls,trace=sha(json.dumps(ref).encode()))
    print(json.dumps(dict(so=sha(so),results=results,scope='ARMv7; Create returns a controlled ID without writing fields. Successful resize final dimensions not modeled.')))


if __name__=='__main__':main()
