"""ARMv7 texture invalidation: isolated and linked to ensure/flush."""
import io,itertools,json,struct,tempfile,subprocess
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import BASE,OBJ,STACK,STOP,sha
from route_check import require
from texture_info_check import pinned
from png_meta_check import arm_word,compile_c,emulator
from cross import region

ENTRY=0x182598
ENSURE=0x182500
FLUSH=0x1811bc
CREATE=0x182104
SETTINGS=0x180b28
ALT=OBJ+128
OTHER=OBJ+256
MASK=0xffffffff
FIELDS=['g_UsingGL2','g_CurrActiveTexture','g_pBlankTexture','_pLastTexture',
        'g_numTextureSwaps','FuncPtr_glBindTexture','_pLastActualTexture','FuncPtr_glDisable']
DELETES=['del_tex','del_fb','del_rb','del_fb_oes','del_rb_oes']
CASES=list(itertools.product([0,1,2],range(8),[0,OBJ],[0,OBJ,OTHER],[73,MASK],[0,1]))


def resolve(so):
    elf=ELFFile(io.BytesIO(so));tab=elf.get_section_by_name('.dynsym')
    def symbol(n):
        sym,=tab.get_symbol_by_name(n)
        return sym['st_value']
    require(symbol('_Z23_InvalidateTextureStatev')==ENTRY,'entry')
    base=0x1825ac+arm_word(so,0x182678)
    defs={}
    for i,name in enumerate(FIELDS):
        va=(base+arm_word(so,0x18267c+i*4))&MASK
        ptr,=struct.unpack('<I',region(elf,va,4))
        require(ptr==symbol(name),(hex(va),name,hex(ptr),hex(symbol(name))))
        defs[name]=ptr
    for k,n in zip(DELETES,['Textures','Framebuffers','Renderbuffers','FramebuffersOES','RenderbuffersOES']):
        defs[k]=symbol('FuncPtr_glDelete'+n)
    return defs


def machine(data,orig,defs,linked):
    vm,entry=emulator(data,[*defs.values(),0x800000,CREATE,SETTINGS,ENSURE])
    def put(p,*v):vm.mem_write(p,struct.pack('<%dI'%len(v),*v))
    def get(p):return struct.unpack('<I',vm.mem_read(p,4))[0]
    def state():
        return [get(defs[k]) for k in FIELDS[:3]]+[get(defs['_pLastTexture']+4*i) for i in range(8)]+[
            get(defs['g_numTextureSwaps']),get(defs['_pLastActualTexture']),get(OBJ+20)]
    events=[];perturb=0
    def observe(cpu,pc,length,label):
        args=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(3)]
        argc={'disable':1,'bind':2,'settings':0,'ensure':3,'flush':1,'create':3}
        events.append([label,args[:argc[label]],state()])
        if linked and label in ('ensure','flush'):return
        if label=='disable' and perturb:put(defs['g_UsingGL2'],1)
        if label in ('create','ensure'):
            if label=='create':put(OBJ+20,91)
            if perturb:put(defs['g_pBlankTexture'],ALT)
        cpu.reg_write(a.UC_ARM_REG_R0,0xfeed);cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    hooks={0x800000:'disable',0x800004:'bind',SETTINGS:'settings'}
    if linked:
        hooks[CREATE]='create'
        if orig:hooks.update({ENSURE:'ensure',FLUSH:'flush'})
        else:
            table=ELFFile(io.BytesIO(data)).get_section_by_name('.symtab')
            for key in ('ensure','flush'):
                sym,=table.get_symbol_by_name(key)
                require(sym['st_size']>0 and isinstance(sym['st_shndx'],int),'missing body')
                hooks[sym['st_value']]=key
    else:hooks[ENSURE]='ensure'
    put(defs['FuncPtr_glDisable'],0x800000);put(defs['FuncPtr_glBindTexture'],0x800004)
    for pc,name in hooks.items():vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc,user_data=name)
    def run(case):
        nonlocal perturb
        backend,stage,blank,prior,handle,perturb=case
        events.clear()
        for key,val in zip(FIELDS[:3],[backend,stage,blank]):put(defs[key],val)
        put(defs['_pLastTexture'],*[prior if j==stage else OTHER for j in range(8)])
        put(defs['g_numTextureSwaps'],11);put(defs['_pLastActualTexture'],OTHER)
        put(OBJ,6,8,8,0,0,handle,MASK,MASK,MASK);put(ALT+20,117)
        vm.reg_write(a.UC_ARM_REG_SP,STACK);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.emu_start(ENTRY if orig else entry,STOP,count=2048)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==STACK,'return')
        return [list(events),state()]
    return run


def validate(c,row,linked):
    gl,stage,blank,prior,handle,perturb=c
    events,state=row
    slots=[prior if j==stage else OTHER for j in range(8)]
    seq=[];swaps=11;actual=OTHER
    if gl==0:
        slots[0]=actual=0;seq.append(['disable',[0xde1]])
        if perturb:gl=1
    if gl==1:
        swaps+=int(slots[stage]!=blank);slots[stage]=0
        if blank:
            seq.append(['ensure',[blank,0,MASK]])
            if linked and handle==MASK:
                seq.extend([['flush',[blank]],['create',[blank,0,MASK]]]);handle=91
            if perturb and (not linked or handle==91):blank=ALT
            seq.extend([['bind',[0xde1,117 if blank==ALT else handle]],['settings',[]]])
    require([e[:2] for e in events]==seq,(c,seq,events))
    require(state==[gl,stage,blank,*slots,swaps,actual,handle],(c,state))


def main():
    so=pinned();base=resolve(so);results={};controls={}
    with tempfile.TemporaryDirectory() as td:
        for linked in (False,True):
            defs=dict(base,settings=SETTINGS);files=['invalidate_texture.c']
            if linked:
                defs.update(create=CREATE,gl2=base['g_UsingGL2'])
                files.append('life.c')
            else:defs['ensure']=ENSURE
            fn=machine(so,True,defs,linked);ref=[fn(c) for c in CASES]
            for case,row in zip(CASES,ref):validate(case,row,linked)
            def test(opt,mutation=None):
                data=compile_c(Path(td),'invalidate',files,defs,opt,mutation)
                call=machine(data,False,defs,linked)
                return [call(c) for c in CASES],sha(data)
            builds={}
            if linked:
                # Normal -O2 may inline flush. Check all observable calls and state
                # there, plus a separate no-inline build for internal entry order.
                def observable(row):
                    return [[e for e in row[0] if e[0] not in ('ensure','flush')],row[1]]
                optimized,builds['-O2']=test('-O2')
                for c,x,y in zip(CASES,ref,optimized,strict=True):
                    require(observable(x)==observable(y),('optimized',c))
                exe=Path(td)/'linked'
                subprocess.run(['clang','--target=armv7a-none-eabi','-marm','-O2','-fno-inline-functions',
                    '-ffreestanding','-nostdlib','-Wl,-Ttext=0x900000','-Wl,-e,invalidate',
                    *[f'-Wl,--defsym={n}={v:#x}' for n,v in defs.items()],
                    *[str(BASE/n) for n in files],'-o',str(exe)],check=True)
                binary=exe.read_bytes();builds['-O2-noinline']=sha(binary)
                call=machine(binary,False,defs,True)
                for c,x in zip(CASES,ref,strict=True):require(x==call(c),('entry order',c))
            for opt in (['-O0'] if linked else ['-O0','-O2']):
                out,builds[opt]=test(opt)
                for c,x,y in zip(CASES,ref,out,strict=True):require(x==y,(c,x,y))
            results['linked' if linked else 'unit']=dict(cases=len(ref),builds=builds,trace=sha(json.dumps(ref).encode()))
            if not linked:
                for label,old,new in [('args','ensure(blank,0,-1)','ensure(blank,-1,0)'),
                                      ('stale','g_pBlankTexture->texture','blank->texture'),
                                      ('stage','_pLastTexture[stage]=0','_pLastTexture[0]=0'),
                                      ('recheck','        backend=g_UsingGL2;', '        return;')]:
                    out,_=test('-O2',('invalidate_texture.c',old,new))
                    controls[label]=sum(x!=y for x,y in zip(ref,out,strict=True));require(controls[label],label)
    print(json.dumps(dict(so=sha(so),results=results,controls=controls,
        sources={n:sha((BASE/n).read_bytes()) for n in ['invalidate_texture.c','invalidate_texture_check.py','life.c','life.h']},
        scope='ARMv7 synthetic eight-stage state, controlled create/GL/settings; callback mutations are probes, not live behavior.')))


if __name__=='__main__':main()
