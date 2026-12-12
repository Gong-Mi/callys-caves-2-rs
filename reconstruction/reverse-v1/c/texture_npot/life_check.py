"""Observe ARMv7 texture invalidation and all four handle slots, no GL calls."""
import io, itertools, json, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
from collections import Counter
from elftools.elf.elffile import ELFFile
from check import BASE, APK, sha
from cross import TARGETS, region

# Truth sets indexed by the upper nibble of the low flags byte (bits 4..6).
TRIGGER={0:{2,3,6,7},1:{4,5},2:{1,5}}
CASES=list(itertools.product([0,1,2],[16*i+j for i in range(8) for j in (0,0x8f)],
                             range(32),[0,1],[-1,0,1,2,3],[1]))
CASES += [(g,0,mask,0,-1,2) for g in (0,1,2) for mask in range(32)]
CASES += [(0,0,31,1,m,0) for m in (-1,0,1,2,3)]

def predict(case):
    g,flags,mask,inv,mip,kind=case
    live=[bool(mask & (1<<i)) for i in range(4)]
    handles=[i*11+(mask>>4) if live[i] else 0xffffffff for i in range(4)]
    redo=kind==1 and (not live[0] or ((flags>>4)&7) in TRIGGER.get(mip,set()))
    events=[]
    if redo or kind==2:
        routes=[1,2,3,3] if g==1 else [1,4,5,5]
        events=[route*16+i for i,route in enumerate(routes) if live[i]]
        handles=[0xffffffff]*4
    if redo:
        events.append(128)
    row=events+[0]*(5-len(events))+([inv,mip&0xffffffff] if redo else [0,0])+handles+[flags,0]
    return struct.pack('<13I',*row)


def build(tmp,so,opt,source):
    target,qemu,flags,start=TARGETS['armeabi-v7a']
    args=['clang','--target='+target,*flags,'-fno-pic','-fno-pie','-ffreestanding','-fno-stack-protector',
          '-nostdlib','-static','-fuse-ld=lld','-I.','-I',str(BASE),'-Wl,--image-base=0x10000',
          '-Wl,-Ttext=0x1000000','-Wl,-e,_start',str(BASE/'life_guest.c')]
    asm='.text\n.global _start\n_start:\n'+start+'\n'
    bound={}
    if opt=='original':
        args.extend(['-DORIGINAL','-O2'])
        elf=ELFFile(io.BytesIO(so))
        table=elf.get_section_by_name('.dynsym')
        def sym(n):
            s,=table.get_symbol_by_name(n)
            return s['st_value'],s['st_size']
        def word(va):
            return struct.unpack('<I',region(elf,va,4))[0]
        for name,label,va in [('_ZN8Graphics12FlushTextureEPv','flush',0x1811bc),
                              ('_Z23_CreateTextureIfInvalidP7Textureb10eMipEnable','ensure',0x182500)]:
            address,size=sym(name)
            if address!=va: raise ValueError(name)
            bound[va]=region(elf,va,size)
            asm+=f'.section .{label},"ax"\n.global {label}\n{label}:\n.byte '+','.join(map(str,bound[va]))+'\n'
            args.append(f'-Wl,--section-start=.{label}={va:#x}')
        asm+='.section .creator,"ax"\n b create\n'
        args.append('-Wl,--section-start=.creator=0x182104')
        got=0x1811d8+word(0x181304)
        cells={}
        for i,(label,name) in enumerate([('del_tex','FuncPtr_glDeleteTextures'),('gl2','g_UsingGL2'),
            ('del_fb_oes','FuncPtr_glDeleteFramebuffersOES'),('del_rb_oes','FuncPtr_glDeleteRenderbuffersOES'),
            ('del_rb','FuncPtr_glDeleteRenderbuffers'),('del_fb','FuncPtr_glDeleteFramebuffers')]):
            slot=(got+word(0x181308+4*i))&0xffffffff
            va,size=sym(name)
            if word(slot)!=va or size!=4: raise ValueError(name)
            bound[slot]=region(elf,slot,4)
            cells[slot]=f'.word {va}'
            cells[va]=f'.global {label}\n{label}: .word 0'
        base=min(cells)
        asm+='.section .dispatch,"aw"\n'
        for va,line in sorted(cells.items()):
            asm+=f'.org {va-base}\n{line}\n'
        args.append(f'-Wl,--section-start=.dispatch={base:#x}')
    else:
        args.extend([opt,str(source)])
    (tmp/'boot.S').write_text(asm)
    subprocess.run(args+['boot.S','-o','guest'],check=True,cwd=tmp,timeout=45)
    binary=(tmp/'guest').read_bytes()
    linked=ELFFile(io.BytesIO(binary))
    for va,data in bound.items():
        if region(linked,va,len(data))!=data: raise ValueError('binding drift')
    with (tmp/'stream').open('wb') as out:
        subprocess.run([qemu,'./guest'],check=True,cwd=tmp,timeout=20,stdout=out)
    data=(tmp/'stream').read_bytes()
    if len(data)!=len(CASES)*52: raise ValueError('bad length')
    return data,sha(binary)


def main():
    raw=Path(sys.argv[1]).read_bytes()
    if sha(raw)!=APK: raise ValueError('wrong APK')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        so=z.read('lib/armeabi-v7a/libyoyo.so')
    ref=b''.join(map(predict,CASES))
    source=BASE/'life.c'
    runs={}
    controls={}
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory)
        (tmp/'life_vectors.h').write_text('#define CASES %d\nstatic const int inputs[][6]={'%len(CASES)+
            ','.join('{%d,%d,%d,%d,%d,%d}'%c for c in CASES)+'};\n')
        for opt in ['original','-O0','-O2']:
            out,digest=build(tmp,so,opt,source)
            if out!=ref:
                i=next(i for i,(a,b) in enumerate(zip(out,ref)) if a!=b)//52
                raise ValueError((CASES[i],struct.unpack_from('<13I',out,52*i),struct.unpack_from('<13I',ref,52*i)))
            runs[opt]=dict(elf=digest,output=sha(out))
        for name,old,new in [('mode1','& 0x60','& 0x40'),('handle_zero','t->texture != UINT32_MAX','t->texture != UINT32_MAX && t->texture'),
                            ('gl','gl2 == 1 ? del_fb','gl2 != 0 ? del_fb'),('order','flush(t);\n        create(t, invalidate, mip);','create(t, invalidate, mip);\n        flush(t);')]:
            text=source.read_text()
            if text.count(old)!=1: raise ValueError('mutant drift')
            mutant=tmp/'mutant.c'
            mutant.write_text(text.replace(old,new))
            out,_=build(tmp,so,'-O2',mutant)
            bad=[i for i in range(len(CASES)) if out[52*i:52*i+52]!=ref[52*i:52*i+52]]
            if not bad: raise ValueError(name)
            controls[name]=dict(first=CASES[bad[0]],mismatches=len(bad))
    print(json.dumps(dict(apk=APK,so=sha(so),runs=runs,controls=controls,cases=len(CASES),
        kinds=Counter(c[-1] for c in CASES),qemu=subprocess.check_output(['qemu-arm','--version'],text=True).splitlines()[0],
        sources={n:sha((BASE/n).read_bytes()) for n in ['life.h','life.c','life_guest.c','life_check.py','cross.py','check.py']},
        scope='ARMv7; real ensure and flush, synthetic GL deletion observers and create boundary'),indent=2))


if __name__=='__main__':
    main()
