"""Differential for ARMv7 ReadPNG transform and row setup, controlled libpng."""
import io,json,struct,subprocess,sys,tempfile,zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import APK,BASE,sha,OBJ,STACK,STOP
from route_check import require,pages

SITES={0x189f80:'depth',0x189f94:'color',0x18a1f8:'transparency',0x18a1d4:'gray',
       0x18a1b0:'alpha',0x18a000:'header',0x18a220:'palette',0x18a030:'update',
       0x18a040:'stride',0x18a160:'alloc_bytes',0x18a068:'alloc_bytes',0x18a0cc:'image'}
STUB={0x710000+4*i:name for i,name in enumerate(sorted(set(SITES.values())))}
PIX=0x4000000
ROWS=0x6000000


def model(tmp,opt,src):
    out=tmp/'model'
    subprocess.run(['clang','--target=armv7a-none-eabi','-marm',opt,'-ffreestanding','-fno-vectorize','-fno-slp-vectorize',
                    '-nostdlib','-Wl,-Ttext=0x900000','-Wl,-e,png_rows',
                    *[f'-Wl,--defsym={name}={addr:#x}' for addr,name in STUB.items()],
                    str(src),'-o',str(out)],check=True)
    return out.read_bytes()


def machine(data,original):
    elf=ELFFile(io.BytesIO(data))
    vm=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    for seg in elf.iter_segments():
        if seg['p_type']=='PT_LOAD':
            va=seg['p_vaddr']; lo=va&~4095
            vm.mem_map(lo,(va-lo+seg['p_memsz']+4095)&~4095)
            vm.mem_write(va,seg.data())
    for page in [STACK&~4095,STOP,OBJ&~4095]: vm.mem_map(page,4096)
    if not original: vm.mem_map(0x710000,4096)
    vm.mem_map(ROWS,16384)
    def put(addr,v): vm.mem_write(addr,struct.pack('<I',v))
    def get(addr): return struct.unpack('<I',vm.mem_read(addr,4))[0]
    sites=SITES if original else STUB
    trace=[]
    def observe(cpu,pc,size,ctx):
        name=sites[pc]
        w,h,typ,bits,trns,step,pre=case
        sp=cpu.reg_read(a.UC_ARM_REG_SP)
        arg=[cpu.reg_read(a.UC_ARM_REG_R0+i) for i in range(4)]+[get(sp+4*i) for i in range(5)]
        rv=0
        payload=[]
        if name!='alloc_bytes': require(arg[0]==0x1111,'reader')
        if name in ('depth','color','transparency','header','update','stride'):
            require(arg[1]==0x2222,'info')
        if name=='depth': rv=bits
        elif name=='color': rv=typ
        elif name=='transparency':
            require(arg[2]==arg[4]==0,'tRNS out params')
            rv=int(trns>=0)
            if rv: put(arg[3],trns)
        elif name=='alpha': payload=arg[1:3]
        elif name=='header':
            for p,v in zip(arg[2:6],[w,h,bits,typ]): put(p,v)
            require(arg[6:9]==[0,0,0],'header optionals')
        elif name=='stride': rv=step
        elif name=='alloc_bytes':
            payload=[arg[0]]
            rv=ROWS if get(OBJ+32) else PIX
        elif name=='image':
            require(arg[1]==ROWS,'rows pointer')
            payload=[sha(bytes(cpu.mem_read(ROWS,h*4)))]
        trace.append((name,payload))
        cpu.reg_write(a.UC_ARM_REG_R0,rv)
        cpu.reg_write(a.UC_ARM_REG_PC,pc+4 if original else cpu.reg_read(a.UC_ARM_REG_LR))
    for pc in sites: vm.hook_add(u.UC_HOOK_CODE,observe,begin=pc,end=pc)
    case=None
    def call(vector):
        nonlocal case
        case=vector
        trace.clear()
        w,h,typ,bits,trns,step,pre=case
        vm.mem_write(OBJ,struct.pack('<10I',0,0,0,0,0,0x1111,0x2222,0,PIX if pre else 0,0))
        vm.mem_write(ROWS,b'\xa5'*(4*h+4))
        vm.reg_write(a.UC_ARM_REG_SP,STACK)
        vm.reg_write(a.UC_ARM_REG_LR,STOP)
        vm.reg_write(a.UC_ARM_REG_R0,OBJ)
        vm.reg_write(a.UC_ARM_REG_R4,0)
        put(STACK+24,OBJ); put(STACK+60,STOP)
        vm.emu_start(0x189f74 if original else elf['e_entry'],STOP,count=100000)
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_R0)==1,'return')
        require([get(OBJ+i) for i in (12,16,32,36)]==[w,h,PIX,ROWS],'fields')
        require(get(ROWS+4*h)==0xa5a5a5a5,'row guard')
        return list(trace)
    return call


def main():
    raw=Path(sys.argv[1]).read_bytes()
    require(sha(raw)==APK,'APK')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        so=z.read('lib/armeabi-v7a/libyoyo.so'); game=z.read('assets/game.droid')
    pos=8
    while game[pos:pos+4]!=b'TXTR': pos+=8+struct.unpack_from('<I',game,pos+4)[0]
    cases=[]
    for i,(w,h) in enumerate(pages(game)):
        record,=struct.unpack_from('<I',game,pos+12+4*i)
        start,=struct.unpack_from('<I',game,record+4)
        bits,typ=game[start+24:start+26]
        cursor=start+8; trns=-1
        while True:
            length,tag=struct.unpack_from('>I4s',game,cursor)
            if tag==b'tRNS': trns=length
            if tag==b'IEND': break
            cursor+=length+12
        cases.append((w,h,typ,bits,trns,w*4,0))
    for typ,trns in [(0,-1),(2,-1),(3,-1),(3,0),(3,7),(4,-1),(6,-1)]:
        for pre in [0,1]:
            for step in (52,64): cases.append((13,7,typ,8,trns,step,pre))
    original=machine(so,True)
    ref=[original(v) for v in cases]
    for v,trace in zip(cases,ref):
        w,h,typ,bits,trns,step,pre=v
        expected=sha(b''.join(struct.pack('<I',PIX+i*step) for i in range(h)))
        require(trace[-1]==('image',[expected]),'row address check')
        require([p[0] for name,p in trace if name=='alloc_bytes']==([] if pre else [h*step])+[h*4],'allocations')
    src=BASE/'png_rows.c'
    controls={}
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        for opt in ('-O0','-O2'):
            fn=machine(model(tmp,opt,src),False)
            for v,want in zip(cases,ref):
                actual=fn(v)
                require(actual==want,(v,want,actual))
        for tag,old,new in [('skip_update','    update(f->reader','    if (type!=3) update(f->reader'),
                            ('fixed_stride','i*step','i*w*4'),('ignore_trns','type==3 && !transparent','type==3')]:
            text=src.read_text(); require(text.count(old)==1,'anchor')
            mutant=tmp/'mutant.c'; mutant.write_text(text.replace(old,new))
            fn=machine(model(tmp,'-O2',mutant),False)
            controls[tag]=sum(fn(v)!=want for v,want in zip(cases,ref))
            require(controls[tag],tag)
    print(json.dumps(dict(apk=APK,so=sha(so),cases=len(cases),page_inputs=cases[:4],
        trace=sha(json.dumps(ref).encode()),controls=controls,first_page_calls=[k for k,v in ref[0]],
        scope='ARMv7 ReadPNG after read_info, successful allocation; libpng observations not decoded pixels',
        sources={f:sha((BASE/f).read_bytes()) for f in ['png_rows.c','png_rows_check.py']}),indent=2))


if __name__=='__main__': main()
