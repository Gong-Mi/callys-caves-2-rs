"""ARMv7 in-place ReadPNGFile + HalfTextureRGBA through QEMU Linux user."""
import io, json, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
import numpy as np
from elftools.elf.elffile import ELFFile
from check import APK, BASE, sha
from copy_check import cases
from cross import TARGETS, region
from route_check import require


def vectors(game,small):
    if not small:
        for w,h,dw,dh,pixels in cases(game):
            if w==dw and h==dh and w>=128:
                yield w,h,pixels,2,1
    rng=np.random.default_rng(207)
    for w,h in [(2,2),(3,3),(13,7),(1,8),(8,1),(8,8),(32,17),(7,13),(63,32)]:
        data=rng.integers(0,256,(h,w,4),dtype=np.uint8).tobytes()
        for scale in (1,2,3,4,8):
            for allow in (0,1):
                yield w,h,data,scale,allow
    # Three fully transparent colors and one opaque black pixel.
    yield 2,2,bytes.fromhex('ff000000 00ff0000 0000ff00 000000ff'),2,1


def prepare(tmp,game,small):
    ref=bytearray()
    rows=[]
    with (tmp/'pixels').open('wb') as f:
        for i,(w,h,data,scale,allow) in enumerate(vectors(game,small)):
            offset=f.tell()//4
            guard=b'\x5a'*4
            f.write(bytes(36)+guard+data+guard)
            factor=scale if allow else 1
            cached=1 if allow else scale
            buf=np.frombuffer(data,dtype=np.uint8).reshape(-1,4).copy()
            width,height=w,h
            steps=0
            # In this caller floor-halving only: origin of each block is 2*x,2*y.
            # For odd extents the fractional increment never reaches one extra pixel.
            while (factor>>steps)>1 and min(width,height)>1:
                src=buf[:width*height].reshape(height,width,4)
                nw,nh=width//2,height//2
                blocks=src[:2*nh,:2*nw].reshape(nh,2,nw,2,4)
                buf[:nw*nh]=(blocks.sum(axis=(1,3),dtype=np.uint16)//4).reshape(-1,4)
                width,height=nw,nh
                steps+=1
            summary=[width//factor,height//factor,width,height,width//cached,height//cached,1,0,i]
            ref.extend(struct.pack('<9I',*summary)+guard+buf.tobytes()+guard)
            rows.append((offset,w,h,scale,allow))
    (tmp/'half_vectors.h').write_text('#define OUTPUT_BYTES %d\nstatic const int vectors[][5]={'%len(ref)+
        ','.join('{%d,%d,%d,%d,%d}'%v for v in rows)+'};\n')
    return ref,rows


def build(tmp,so,opt,model):
    triple,exe,flags,start=TARGETS['armeabi-v7a']
    asm='.text\n.global _start\n_start:\n'+start+'\n.section .data\n.balign 4\n.global output\noutput:\n.incbin "pixels"\n'
    args=['clang','--target='+triple,*flags,'-fno-pic','-fno-pie','-ffreestanding','-nostdlib',
          '-fno-stack-protector','-static','-fuse-ld=lld','-I.','-Wl,--image-base=0x10000',
          '-Wl,-Ttext=0x1000000','-Wl,-e,_start',str(BASE/'half_guest.c')]
    chunks={}
    if opt=='original':
        elf=ELFFile(io.BytesIO(so))
        table=elf.get_section_by_name('.dynsym')
        args+=['-O2','-Wl,--section-start=.cached_png=0x532fcc','-Wl,--section-start=.scale_word=0x3f5028']
        for key,label in [('_Z11ReadPNGFilePviPiS0_b','read_file'),('_Z15HalfTextureRGBAiiPjiiS_','half_rgba'),('__divsi3','division')]:
            sym,=table.get_symbol_by_name(key)
            va=sym['st_value']
            chunks[va]=(label,region(elf,va,sym['st_size']))
        for literal,pc,addr,label in [(0x18a3a8,0x18a268,0x532fcc,'cache_slot'),(0x18a3ac,0x18a26c,0x3f5028,'scale_slot')]:
            va=pc+8+struct.unpack('<I',region(elf,literal,4))[0]
            payload=region(elf,va,4)
            require(payload==struct.pack('<I',addr),label)
            chunks[va]=(label,payload)
        for va,(label,data) in chunks.items():
            asm+=f'.section .p{label},"ax"\n.global {label}\n{label}:\n.byte '+','.join(map(str,data))+'\n'
            args.append(f'-Wl,--section-start=.p{label}={va:#x}')
        for va,label in [(0x27c524,'allocate_png'),(0x27d1d0,'delete_png'),(0x189e80,'decode_png')]:
            asm+=f'.section .s{label},"ax"\n b {label}\n'
            args.append(f'-Wl,--section-start=.s{label}={va:#x}')
    else:
        args+=[opt,'-mcpu=cortex-a15',str(BASE/'png_read.c'),str(model)]
    (tmp/'boot.S').write_text(asm)
    subprocess.run(args+['boot.S','-o','guest'],cwd=tmp,check=True,timeout=45)
    binary=(tmp/'guest').read_bytes()
    linked=ELFFile(io.BytesIO(binary))
    for va,(_,data) in chunks.items():
        require(region(linked,va,len(data))==data,'original body mismatch')
    with (tmp/'out').open('wb') as out:
        subprocess.run([exe,'./guest'],cwd=tmp,stdout=out,check=True,timeout=45)
    return (tmp/'out').read_bytes(),sha(binary)


def main():
    raw=Path(sys.argv[1]).read_bytes()
    require(sha(raw)==APK,'APK')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        game=z.read('assets/game.droid')
        so=z.read('lib/armeabi-v7a/libyoyo.so')
    runs={}
    controls={}
    source=BASE/'half_rgba.c'
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory)
        (tmp/'model_layout.h').write_text((BASE/'png_read.c').read_text().split('extern PNGFile')[0])
        ref,rows=prepare(tmp,game,False)
        require(len([r for r in rows if r[1]>=128])==4,'page coverage')
        for opt in ['original','-O0','-O2']:
            out,digest=build(tmp,so,opt,source)
            require(len(out)==len(ref),('length',len(out),len(ref)))
            if out!=ref:
                idx=next(i for i,(v,e) in enumerate(zip(out,ref)) if v!=e)
                raise ValueError((opt,idx,out[idx],ref[idx]))
            runs[opt]=dict(elf=digest,stream=sha(out))
        witnesses=[]
        for offset,w,h,scale,allow in rows:
            if w>=128 or offset==rows[-1][0] or (w==13 and scale==2 and allow):
                witnesses.append(dict(input=[w,h,scale,allow],report_internal_cached=struct.unpack_from('<6I',out,offset*4),
                                      first_pixel=out[offset*4+40:offset*4+44].hex()))
        small,subset=prepare(tmp,game,True)
        for tag,old,new in [('round','sum >> 2','(sum+2) >> 2'),('alpha','shift<32','shift<24'),
                            ('stride','p[sw+1]','p[sw]')]:
            text=source.read_text()
            require(text.count(old)==1,'mutant anchor')
            mutant=tmp/'mutant.c'
            mutant.write_text(text.replace(old,new))
            out,_=build(tmp,so,'-O2',mutant)
            require(len(out)==len(small),'truncated mutant')
            bad=0
            for offset,w,h,_,_ in subset:
                start=offset*4+40
                end=start+w*h*4
                if out[start:end]!=small[start:end]: bad+=1
            require(bad,tag)
            controls[tag]=bad
    print(json.dumps(dict(apk=APK,so=sha(so),runs=runs,cases=len(rows),controls=controls,
        control_cases=len(subset),witnesses=witnesses,numpy=np.__version__,
        qemu=subprocess.check_output(['qemu-arm','--version'],text=True).splitlines()[0],
        sources={n:sha((BASE/n).read_bytes()) for n in ['half_rgba.c','half_guest.c','half_check.py','png_read.c','copy_check.py','cross.py','route_check.py','check.py']},
        scope='ARMv7 ReadPNGFile + HalfTextureRGBA; injected decoded pixels, not libpng or GL; positive factors'),indent=2))


if __name__=='__main__':
    main()
