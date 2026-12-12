#!/data/data/com.termux/files/usr/bin/python3
"""ARMv7 original-vs-C differential for FreePNG and FreePNGFile."""
import io, json, struct, subprocess, sys, tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import sha, STOP, STACK, OBJ
from texture_info_check import pinned

BASE = Path(__file__).resolve().parent
PNG_DESTROY = 0x2a7e2c
DELETE_ARRAY = 0x27d1d4
DELETE_SCALAR = 0x27d1d0
PNG = OBJ + 0x100
INFO = OBJ + 0x140
END = OBJ + 0x180
PIX = OBJ + 0x1c0
ROWS = OBJ + 0x200
REPLACEMENT = OBJ + 0x300
CURRENT = 0x532fcc
CALLS = {PNG_DESTROY:'png_destroy', DELETE_ARRAY:'delete[]', DELETE_SCALAR:'delete'}


def require(ok, msg):
    if not ok: raise AssertionError(msg)


def static(so):
    require(sha(so)=="3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a",'libyoyo SHA')
    elf=ELFFile(io.BytesIO(so))
    expected={'_Z7FreePNGP9yyPNGFile':(0x189b3c,60), '_Z11FreePNGFilev':(0x18a518,52)}
    for name,pair in expected.items():
        s=elf.get_section_by_name('.dynsym').get_symbol_by_name(name)[0]
        require((s['st_value'],s['st_size'])==pair,('symbol',name,s['st_value'],s['st_size']))
    return elf


def build(tmp,opt):
    out=tmp/('c-'+opt[2:])
    defs={'png_destroy_read_struct':PNG_DESTROY,'delete_array':DELETE_ARRAY,
          'delete_scalar':DELETE_SCALAR,'current_png':CURRENT}
    subprocess.run(['clang','--target=armv7a-none-eabi','-mcpu=cortex-a15','-marm',opt,
        '-ffreestanding','-fno-builtin','-nostdlib','-Wl,-Ttext=0x900000','-Wl,-e,free_png_file',
        *['-Wl,--defsym='+k+'='+hex(v) for k,v in defs.items()],str(BASE/'png_free.c'),'-o',str(out)],check=True)
    data=out.read_bytes()
    e=ELFFile(io.BytesIO(data)); require(e['e_machine']=='EM_ARM' and e['e_type']=='ET_EXEC','C target ELF')
    return data


def runner(data,original,scenario):
    e=ELFFile(io.BytesIO(data)); vm=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    mapped=set()
    def reserve(addr,size):
        for p in range(addr&~4095,(addr+size+4095)&~4095,4096):
            if p not in mapped: vm.mem_map(p,4096); mapped.add(p)
    for seg in e.iter_segments():
        if seg['p_type']=='PT_LOAD':
            reserve(seg['p_vaddr'],seg['p_memsz']); vm.mem_write(seg['p_vaddr'],seg.data())
    for p in [STOP,STACK,OBJ,CURRENT,*CALLS]: reserve(p,4)
    def word(p): return struct.unpack('<I',vm.mem_read(p,4))[0]
    def put(p,x): vm.mem_write(p,struct.pack('<I',x&0xffffffff))
    def reg(i): return vm.reg_read(a.UC_ARM_REG_R0+i)
    state={'events':[],'swap':scenario=='replace','original':original}
    # all callback-visible values begin with exact ARM32 pointer words
    vm.mem_write(OBJ,b'\x00'*40)
    for off,val in [(0x14,PNG),(0x18,INFO),(0x1c,END),(0x20,PIX),(0x24,ROWS)]: put(OBJ+off,val)
    vm.mem_write(PNG,b'P'*16); vm.mem_write(INFO,b'I'*16); vm.mem_write(END,b'E'*16)
    vm.mem_write(PIX,b'X'*16); vm.mem_write(ROWS,b'R'*16)
    replacement=bytearray(40)
    for off,val in [(0x14,PNG),(0x18,INFO),(0x1c,END),(0x20,PIX),(0x24,ROWS)]: struct.pack_into('<I',replacement,off,val)
    vm.mem_write(REPLACEMENT,bytes(replacement))
    if scenario in ('rows_only','neither'): put(OBJ+32,0)
    if scenario in ('pixels_only','neither'): put(OBJ+36,0)
    initial=OBJ if scenario!='empty' else 0; put(CURRENT,initial)
    def callback(cpu,pc,size,ctx):
        addr=pc
        if addr==PNG_DESTROY:
            require((reg(0),reg(1),reg(2))==(OBJ+20,OBJ+24,OBJ+28),'destroy args')
            state['events'].append(['destroy',word(OBJ+20),word(OBJ+24),word(OBJ+28),word(CURRENT)])
            put(OBJ+20,0); put(OBJ+24,0); put(OBJ+28,0)
            if state['swap']: put(CURRENT,REPLACEMENT)
        elif addr==DELETE_ARRAY:
            p=reg(0); state['events'].append(['delete[]',p,word(CURRENT)])
            require(p in (PIX,ROWS,REPLACEMENT,0,PNG,INFO,END,OBJ),'unexpected delete[] pointer')
        elif addr==DELETE_SCALAR:
            p=reg(0); state['events'].append(['delete',p,word(CURRENT)])
            require(p in (OBJ,REPLACEMENT),'unexpected scalar delete pointer')
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    for addr in CALLS: vm.hook_add(u.UC_HOOK_CODE,callback,begin=addr,end=addr)
    vm.reg_write(a.UC_ARM_REG_SP,STACK); vm.reg_write(a.UC_ARM_REG_LR,STOP)
    entry=0x18a518 if original else e['e_entry']
    vm.emu_start(entry,STOP,count=1024)
    require(vm.reg_read(a.UC_ARM_REG_PC)==STOP,'return sentinel')
    return {'events':state['events'],'cache':word(CURRENT),
            'original_object':bytes(vm.mem_read(OBJ,40)).hex(),
            'replacement':bytes(vm.mem_read(REPLACEMENT,40)).hex(),
            'freed_pointer':state['events'][-1][1] if state['events'] and state['events'][-1][0]=='delete' else None}


def main():
    so=pinned(); static(so)
    vectors=['live','replace','empty','rows_only','pixels_only','neither']
    expected={v:runner(so,True,v) for v in vectors}
    require(expected['empty']['events']==[] and expected['empty']['cache']==0,'empty cache early return')
    require(expected['live']['cache']==0 and expected['live']['events'][0][0]=='destroy','live teardown')
    require(expected['replace']['freed_pointer']==REPLACEMENT,'callback re-read witness')
    with tempfile.TemporaryDirectory(prefix='png-free-') as d:
        td=Path(d); runs={}; controls={}
        for opt in ['-O0','-O2']:
            c=build(td,opt); model={v:runner(c,False,v) for v in vectors}
            require(model==expected,(opt,[(v,expected[v],model[v]) for v in vectors if expected[v]!=model[v]]))
            runs[opt]=sha(json.dumps(model,sort_keys=True).encode())
            # negative control: cache before callback, which must delete OBJ, not replacement
            mutant=td/'mutant.c'; text=(BASE/'png_free.c').read_text()
            needle='    delete_scalar(current_png);'
            require(text.count(needle)==1,'mutant anchor')
            mutant.write_text(text.replace(needle,'    delete_scalar(f);'))
            subprocess.run(['clang','--target=armv7a-none-eabi','-mcpu=cortex-a15','-marm',opt,'-ffreestanding','-fno-builtin','-nostdlib','-Wl,-Ttext=0x900000','-Wl,-e,free_png_file',*['-Wl,--defsym='+k+'='+hex(v) for k,v in {'png_destroy_read_struct':PNG_DESTROY,'delete_array':DELETE_ARRAY,'delete_scalar':DELETE_SCALAR,'current_png':CURRENT}.items()],str(mutant),'-o',str(td/'mutant')],check=True)
            wrong=runner((td/'mutant').read_bytes(),False,'replace')
            require(wrong['freed_pointer']==OBJ and wrong['events'][:-1]==expected['replace']['events'][:-1],'mutation did not isolate stale pointer')
            controls[opt]='re-read-before-callback mutant rejected'
    print(json.dumps({
      'libyoyo_sha256':sha(so),'symbols':{'FreePNG':[0x189b3c,60],'FreePNGFile':[0x18a518,52]},
      'cases':len(vectors),'runs':runs,'negative_controls':controls,'original_witnesses':expected,
      'scope':'ARMv7 Unicorn synthetic-object runs; callbacks for png_destroy_read_struct/delete[]/delete scalar are controlled observers. No APK execution/install.'},indent=2))

if __name__=='__main__': main()
