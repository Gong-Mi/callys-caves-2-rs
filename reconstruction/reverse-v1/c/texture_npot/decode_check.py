"""Pinned, normal RGBA8 page comparison. The shared DEFLATE boundary is explicit."""
import io,json,struct,subprocess,sys,tempfile,zipfile,zlib
from collections import Counter
from pathlib import Path
from PIL import Image, __version__ as pillow
from check import BASE,APK,sha,u
from cross import TARGETS
from route_check import require
from decode_probe import decode,textures


def filtered(png,w,h):
    require(png[24:29]==bytes([8,6,0,0,0]),'only noninterlaced RGBA8')
    pos=8
    ids=[]
    while pos<len(png):
        n,tag=struct.unpack_from('>I4s',png,pos)
        if tag==b'IDAT': ids.append(png[pos+8:pos+8+n])
        pos+=12+n
    raw=zlib.decompress(b''.join(ids))
    require(len(raw)==h*(4*w+1),'scanline size')
    return raw


def reference(tmp,source,opt):
    target,exe,flags,start=TARGETS['armeabi-v7a']
    (tmp/'boot.S').write_text('.text\n.global _start\n_start:\n'+start+
        '\n.section .rodata\n.global filtered\nfiltered:\n.incbin "rows.bin"\n')
    subprocess.run(['clang','--target='+target,*flags,opt,'-ffreestanding','-fno-pic',
        '-fno-stack-protector','-nostdlib','-static','-fuse-ld=lld','-I.',
        '-Wl,-e,_start',str(source),'boot.S','-o','reference'],cwd=tmp,check=True,timeout=30)
    with (tmp/'pixels').open('wb') as out:
        subprocess.run([exe,'./reference'],stdout=out,cwd=tmp,check=True,timeout=30)
    return (tmp/'pixels').read_bytes()


def control_png():
    # Deliberately varied filtered residuals; decode all five PNG predictors.
    def chunk(tag,b):
        return struct.pack('>I',len(b))+tag+b+struct.pack('>I',zlib.crc32(tag+b))
    header=struct.pack('>IIBBBBB',13,10,8,6,0,0,0)
    rows=b''.join(bytes([y%5])+bytes((j*37+y*19+7)&255 for j in range(52)) for y in range(10))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))


def main():
    raw=Path(sys.argv[1]).read_bytes()
    require(sha(raw)==APK,'wrong input')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        so=z.read('lib/armeabi-v7a/libyoyo.so');game=z.read('assets/game.droid')
    result=[]; dims=[]; ref=bytearray(); runs={}; controls={}
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory)
        with (tmp/'rows.bin').open('wb') as stream:
            for i,w,h,flag,png in textures(game):
                pixels,calls=decode(so,png,w,h,flag&1)
                upload,gl_calls=decode(so,png,w,h,flag&1,True)
                with Image.open(io.BytesIO(png)) as im:
                    pillow_pixels=im.convert('RGBA').tobytes()
                require(len(pixels)==4*w*h and pixels==upload==pillow_pixels,('byte mismatch',i))
                require(gl_calls['png_read_row']==h and gl_calls['FreePNG']==1,'upload decode')
                rows=filtered(png,w,h)
                stream.write(rows)
                dims.append((w,h)); ref.extend(pixels)
                result.append(dict(page=i,dims=[w,h],flag=flag,png=sha(png),rgba=sha(pixels),
                    upload=sha(upload),pillow=sha(pillow_pixels),filters=dict(Counter(rows[::4*w+1])),
                    calls=calls,upload_calls=gl_calls))
        require(len(result)==4,'TXTR count')
        (tmp/'page_dims.h').write_text('#define BYTES %d\nstatic const int dims[][2]={'%len(ref)+
            ','.join('{%d,%d}'%d for d in dims)+'};\n')
        source=BASE/'filter_ref.c'
        for opt in ['-O0','-O2']:
            out=reference(tmp,source,opt)
            require(out==ref,('filter mismatch',opt))
            runs[opt]=sha(out)
        extra_png=control_png()
        extra,_=decode(so,extra_png,13,10,0)
        with Image.open(io.BytesIO(extra_png)) as im:
            require(im.convert('RGBA').tobytes()==extra,'synthetic mismatch')
        with (tmp/'rows.bin').open('ab') as stream:
            stream.write(filtered(extra_png,13,10))
        (tmp/'page_dims.h').write_text('#define BYTES %d\nstatic const int dims[][2]={'%(len(ref)+len(extra))+
            ','.join('{%d,%d}'%d for d in dims+[(13,10)])+'};\n')
        require(reference(tmp,source,'-O2')==ref+extra,'synthetic C mismatch')
        for name,old,new in [('alpha','*in++ + prediction','(*in++ + prediction) | ((j&3)==3 ? 255 : 0)'),
                             ('stride','j>=4 ? row[j-4]','j>=3 ? row[j-3]')]:
            text=source.read_text();require(text.count(old)==1,'anchor')
            f=tmp/'mutant.c'; f.write_text(text.replace(old,new))
            out=reference(tmp,f,'-O2');require(len(out)==len(ref)+len(extra),'invalid mutant output')
            offset=0; bad=[]
            for i,(w,h) in enumerate(dims):
                end=offset+4*w*h
                if out[offset:end]!=ref[offset:end]: bad.append(i)
                offset=end
            require(out[offset:]!=extra,name)
            if name=='alpha': require(bad==list(range(len(dims))),'alpha coverage')
            controls[name]=dict(real_pages=bad,synthetic_detected=True)
    print(json.dumps(dict(apk=APK,so=sha(so),game=sha(game),pages=result,pixels=len(ref)//4,
        rows=sum(h for w,h in dims),bytes=len(ref),joined=sha(ref),runs=runs,controls=controls,
        synthetic=dict(png=sha(extra_png),pixels=sha(extra),filters=list(range(5))),
        versions=[pillow,u.__version__,zlib.ZLIB_RUNTIME_VERSION,
            subprocess.check_output(['qemu-arm','--version'],text=True).splitlines()[0],
            subprocess.check_output(['clang','--version'],text=True).splitlines()[0]],
        sources={n:sha((BASE/n).read_bytes()) for n in ('decode_probe.py','decode_check.py','filter_ref.c','check.py','cross.py','route_check.py')},
        scope='Actual ARMv7 ReadPNGFile/ReadPNG and bundled libpng. Shared host zlib, synthetic libc and GL, no GPU or Android runtime.'),indent=2))


if __name__=='__main__': main()
