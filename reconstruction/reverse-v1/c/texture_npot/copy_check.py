"""Compare original ARMv7 CopySurface and C on decoded TXTR pixels and synthetic rows."""
import io, itertools, json, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
from PIL import Image, __version__ as pillow
from elftools.elf.elffile import ELFFile
from cross import TARGETS, region
from check import APK, BASE, sha
from route_check import pages, require


def cases(raw):
    dims=pages(raw)
    pos=8
    while raw[pos:pos+4]!=b'TXTR':
        pos+=8+struct.unpack_from('<I',raw,pos+4)[0]
    for i,(w,h) in enumerate(dims):
        record,=struct.unpack_from('<I',raw,pos+12+4*i)
        start,=struct.unpack_from('<I',raw,record+4)
        with Image.open(io.BytesIO(raw[start:])) as image:
            require(image.size==(w,h),'IHDR')
            rgba=image.convert('RGBA').tobytes()
        yield w,h,w,h,rgba
        # A real crop, not a claim about sprite boundaries or runtime routing.
        crop=b''.join(rgba[4*y*w:4*(y*w+13)] for y in range(7))
        yield 13,7,16,8,crop
    for w,h in itertools.product(range(1,7),repeat=2):
        src=b''.join(struct.pack('<I',i*0x13579+0x80000001) for i in range(w*h))
        for dw,dh in itertools.product([w,w+1],[h,h+2]):
            yield w,h,dw,dh,src
    for w,h,dw,dh in [(0,2,2,2),(2,0,2,2),(0,2,0,2),(2,0,2,0)]:
        yield w,h,dw,dh,b''


def prepare(tmp,raw):
    rows=[]
    manifest=[]
    expected=bytearray()
    guard=struct.pack('<I',0x13141516)
    with (tmp/'input.bin').open('wb') as stream:
        for i,(w,h,dw,dh,data) in enumerate(cases(raw)):
            require(len(data)==4*w*h and dw>=w and dh>=h,'input domain')
            rows.append((w,h,dw,dh,stream.tell()//4))
            stream.write(data or guard)
            active=int(bool(w*h))
            clear=int(bool(active and (dw>w or dh>h)))
            expected.extend(struct.pack('<7I',1,active*h,clear,active,active,0,i)+guard)
            start=len(expected)
            if active:
                for y in range(h):
                    expected.extend(data[y*w*4:(y+1)*w*4])
                    expected.extend(bytes((dw-w)*4))
                expected.extend(bytes((dh-h)*dw*4))
            else:
                expected.extend(guard*(dw*dh))
            if i<8:
                manifest.append(dict(dims=[w,h,dw,dh],src=sha(data),dst=sha(expected[start:])))
            expected.extend(guard)
    (tmp/'copy_cases.h').write_text('#define OUT_WORDS %d\nstatic const unsigned cases[][5]={'%(len(expected)//4)+
        ','.join('{%d,%d,%d,%d,%d}'%row for row in rows)+'};\n')
    return rows,manifest,expected


def build(tmp,so,opt,source):
    triple,exe,flags,start=TARGETS['armeabi-v7a']
    asm='.text\n.global _start\n_start:\n'+start+'\n.section .rodata\n.balign 4\n.global source_words\nsource_words:\n.incbin "input.bin"\n'
    args=['clang','--target='+triple,*flags,'-fno-pic','-fno-pie','-ffreestanding','-fno-stack-protector',
          '-nostdlib','-static','-fuse-ld=lld','-I.','-I',str(BASE),'-Wl,--image-base=0x10000','-Wl,-Ttext=0x1000000',
          '-Wl,-e,_start',str(BASE/'copy_guest.c')]
    payloads={}
    if opt=='original':
        elf=ELFFile(io.BytesIO(so))
        args+=['-O2','-Wl,--section-start=.console=0x3eb70c']
        for va,size,label in [(0x183000,0xdc,'copy_surface'),(0x3ed71c,4,'slot'),(0x34bb74,15,'message')]:
            data=payloads[va]=region(elf,va,size)
            asm+=f'.section .p{label},"ax"\n.global {label}\n{label}:\n.byte '+','.join(map(str,data))+'\n'
            args.append(f'-Wl,--section-start=.p{label}={va:#x}')
        for va,label in [(0xb65bc,'copy_bytes'),(0xb65b0,'clear_bytes'),(0x182500,'create_if_invalid')]:
            asm+=f'.section .s{label},"ax"\n b {label}\n'
            args.append(f'-Wl,--section-start=.s{label}={va:#x}')
    else:
        args.extend([opt,str(source)])
    (tmp/'startup.S').write_text(asm)
    subprocess.run(args+['startup.S','-o','guest'],cwd=tmp,check=True,timeout=45)
    binary=(tmp/'guest').read_bytes()
    linked=ELFFile(io.BytesIO(binary))
    for va,data in payloads.items():
        require(region(linked,va,len(data))==data,'linked bytes')
    with (tmp/'out').open('wb') as out:
        subprocess.run([exe,'./guest'],cwd=tmp,stdout=out,check=True,timeout=30)
    return sha(binary),(tmp/'out').read_bytes()


def main():
    apk=Path(sys.argv[1]).read_bytes()
    require(sha(apk)==APK,'APK')
    with zipfile.ZipFile(io.BytesIO(apk)) as z:
        raw=z.read('assets/game.droid')
        so=z.read('lib/armeabi-v7a/libyoyo.so')
    runs={}
    controls={}
    src=BASE/'copy_surface.c'
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        rows,pages_info,ref=prepare(tmp,raw)
        for opt in ['original','-O0','-O2']:
            digest,out=build(tmp,so,opt,src)
            require(len(out)==len(ref),('length',opt,len(out),len(ref)))
            if out!=ref:
                raise ValueError((opt,'first byte',next(i for i,(a,b) in enumerate(zip(out,ref)) if a!=b)))
            runs[opt]=dict(elf=digest,output=sha(out))
        for name,old,new in [('stride','dst + y*t->width','dst + y*w'),
                             ('clear','t->width > w ||','t->width > w &&'),
                             ('upload','create_if_invalid(t, 1, -1)','create_if_invalid(t, 0, -1)')]:
            text=src.read_text()
            require(text.count(old)==1,'mutant drift')
            mutant=tmp/'mutant.c'
            mutant.write_text(text.replace(old,new))
            _,out=build(tmp,so,'-O2',mutant)
            require(len(out)==len(ref),'invalid mutant output')
            pos=0
            bad=[]
            for i,(w,h,dw,dh,_) in enumerate(rows):
                end=pos+4*(dw*dh+9)
                if out[pos:end]!=ref[pos:end]:
                    bad.append(i)
                pos=end
            require(bad,('uncaught',name))
            controls[name]=dict(count=len(bad),first=bad[0])
    print(json.dumps(dict(apk=APK,so=sha(so),bundle=sha(raw),pillow=pillow,
          qemu=subprocess.check_output(['qemu-arm','--version'],text=True).splitlines()[0],
          clang=subprocess.check_output(['clang','--version'],text=True).splitlines()[0],
          cases=len(rows),full_page_pixels=sum(w*h for w,h in pages(raw)),
          sources={n:sha((BASE/n).read_bytes()) for n in ['copy_check.py','copy_surface.c','copy_surface.h','copy_guest.c','route_check.py','cross.py','check.py']},
          runs=runs,controls=controls,pages_and_crops=pages_info,
          scope='ARMv7 QEMU; synthetic texture, libc, upload and logger; Pillow RGBA, not game decoder or GL'),indent=2))


if __name__=='__main__':
    main()
