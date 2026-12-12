"""Offline ARMv7 ReadPNGFile probe for the four pinned game.droid pages."""
import io,json,struct,sys,zipfile,zlib
from collections import Counter
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import arm_const as a
from check import APK,sha,STOP
from route_check import pages,require


def textures(game):
    pos=8
    while game[pos:pos+4]!=b'TXTR': pos+=8+struct.unpack_from('<I',game,pos+4)[0]
    for i,(w,h) in enumerate(pages(game)):
        rec,=struct.unpack_from('<I',game,pos+12+4*i)
        flag,start=struct.unpack_from('<II',game,rec)
        p=start+8
        while True:
            n,k=struct.unpack_from('>I4s',game,p)
            require(p+12+n<=len(game),'chunk')
            require(zlib.crc32(game[p+4:p+8+n])==struct.unpack_from('>I',game,p+8+n)[0],'crc')
            p+=12+n
            if k==b'IEND': break
        yield i,w,h,flag,game[start:p]


def decode(so,png,w,h,policy,upload=False):
    elf=ELFFile(io.BytesIO(so))
    vm=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    vm.ctl_set_cpu_model(a.UC_CPU_ARM_CORTEX_A15)
    vm.reg_write(a.UC_ARM_REG_C1_C0_2,0xf00000)
    vm.reg_write(a.UC_ARM_REG_FPEXC,0x40000000)
    for seg in elf.iter_segments():
        if seg['p_type']=='PT_LOAD':
            va=seg['p_vaddr'];lo=va&~4095
            vm.mem_map(lo,(va-lo+seg['p_memsz']+4095)&~4095)
            vm.mem_write(va,seg.data())
    stack=0x21f0000; src=0x3000000; heap=0x4000000; ext=0x1000000
    vm.mem_map(STOP,4096);vm.mem_map(0x2100000,0x100000)
    vm.mem_map(src,(len(png)+4095)&~4095);vm.mem_write(src,png)
    vm.mem_map(heap,0x2000000); vm.mem_map(ext,0x2000)
    def put(p,n): vm.mem_write(p,struct.pack('<I',n&0xffffffff))
    def word(p): return struct.unpack('<I',vm.mem_read(p,4))[0]
    def buf(p,n):
        require(n<=0x2000000,'size')
        return bytes(vm.mem_read(p,n)) if n else b''
    def string(p): return buf(p,128).split(b'\0')[0]
    names={}
    for sec in elf.iter_sections():
        if sec['sh_type']!='SHT_REL': continue
        tab=elf.get_section(sec['sh_link'])
        for rel in sec.iter_relocations():
            if rel['r_info_type']==23: continue  # zero-bias RELATIVE
            name=tab.get_symbol(rel['r_info_sym']).name
            dst=ext+4*len(names)
            names[dst]=name
            put(rel['r_offset'],dst)
            put(dst,0xe12fff1e)
    names.update({0x27c524:'new',0x27d14c:'new_array',0x27d1d0:'delete',0x27d1d4:'delete_array'})
    obj=stack+128
    calls=[]; captured=[]
    if upload:
        names[0x182598]='invalidate'
        for i,(slot,name) in enumerate([(0x479bb4,'gen'),(0x479bbc,'bind'),(0x479bb0,'upload')]):
            target=ext+0xc00+i*4
            names[target]=name
            put(slot,target)
    count=Counter(); live={}; streams={}; cursor=heap
    def observe(cpu,pc,size,user):
        nonlocal cursor
        name=names[pc];count[name]+=1
        p,q,n=[cpu.reg_read(a.UC_ARM_REG_R0+j) for j in range(3)]
        rv=0
        if name in ('invalidate','gen','bind','upload'):
            calls.append(name)
            if name=='gen':
                require(p==1,'gen count')
                put(q,113)
            if name=='bind': require((p,q)==(0xde1,113),'bind')
            if name=='upload':
                sp=cpu.reg_read(a.UC_ARM_REG_SP)
                args=[p,q,n,cpu.reg_read(a.UC_ARM_REG_R3)]+[word(sp+4*i) for i in range(5)]
                require(args[:8]==[0xde1,0,0x1908,w,h,0,0x1908,0x1401],args)
                require(live.get(args[8])==w*h*4 and word(obj+20)==0xffffffff,'upload lifetime')
                captured.append(buf(args[8],w*h*4))
        elif name in ('malloc','new','new_array','calloc'):
            length=p*q if name=='calloc' else p
            rv=cursor; cursor+=(max(length,1)+15)&~15
            require(cursor<=heap+0x2000000,'heap budget')
            live[rv]=length
        elif name in ('free','delete','delete_array'):
            if p: require(live.pop(p,None) is not None,('unexpected free',hex(p)))
        elif name in ('memcpy','memmove','memset'):
            require(n<=0x2000000,'copy budget')
            if n: vm.mem_write(p,bytes([q&255])*n if name=='memset' else buf(q,n))
            rv=p
        elif name in ('strcmp','strncmp','memcmp'):
            if name=='memcmp': left,right=buf(p,n),buf(q,n)
            else:
                length=n if name=='strncmp' else 128
                left,right=string(p)[:length],string(q)[:length]
            rv=(left>right)-(left<right)
        elif name=='strlen': rv=len(string(p))
        elif name=='setjmp': rv=0
        elif name=='crc32': rv=zlib.crc32(buf(q,n),p) if q else 0
        elif name in ('inflateInit_','inflateInit2_','inflateReset'):
            bits=q if name=='inflateInit2_' else 15
            streams[p]=zlib.decompressobj(bits)
            put(p+8,0);put(p+20,0)
        elif name=='inflateEnd': del streams[p]
        elif name=='inflate':
            stream=streams[p]
            ip,avail,total,op,space,produced=struct.unpack('<6I',buf(p,24))
            require(0<space<=0x2000000,'inflate output capacity')
            out=stream.decompress(buf(ip,avail),space)
            used=avail-len(stream.unused_data if stream.eof else stream.unconsumed_tail)
            require(0<=used<=avail,'inflate input accounting')
            if out: vm.mem_write(op,out)
            vm.mem_write(p,struct.pack('<6I',ip+used,avail-used,total+used,op+len(out),space-len(out),produced+len(out)))
            rv=1 if stream.eof else (0 if used or out else -5)
        else: raise ValueError(('unmodeled import',name,hex(cpu.reg_read(a.UC_ARM_REG_LR)),count))
        cpu.reg_write(a.UC_ARM_REG_R0,rv&0xffffffff)
        cpu.reg_write(a.UC_ARM_REG_PC,cpu.reg_read(a.UC_ARM_REG_LR))
    vm.hook_add(u.UC_HOOK_CODE,observe,begin=ext,end=ext+4095)
    for addr in names:
        if addr<ext: vm.hook_add(u.UC_HOOK_CODE,observe,begin=addr,end=addr)
    for addr,label in [(0x189e80,'ReadPNG'),(0x189208,'reader'),(0x2a7840,'png_read_image'),
                       (0x2a7488,'png_read_row'),(0x189b3c,'FreePNG')]:
        vm.hook_add(u.UC_HOOK_CODE,lambda cpu,pc,sz,ctx: count.update([ctx]),label,begin=addr,end=addr)
    def run(pc):
        vm.reg_write(a.UC_ARM_REG_SP,stack);vm.reg_write(a.UC_ARM_REG_LR,STOP)
        try: vm.emu_start(pc,STOP,timeout=60000000)
        except u.UcError as e: raise ValueError((hex(vm.reg_read(a.UC_ARM_REG_PC)),hex(vm.reg_read(a.UC_ARM_REG_LR)),count)) from e
        require(vm.reg_read(a.UC_ARM_REG_PC)==STOP and vm.reg_read(a.UC_ARM_REG_SP)==stack,'return')
    require(word(0x532fcc)==0 and word(0x3f5028)==1,'cold state')
    if upload:
        flags=0 if policy else 2
        vm.mem_write(obj,struct.pack('<14I',6,w,h,0,flags,0xffffffff,0xffffffff,0xffffffff,0xffffffff,0,0,src,len(png),0))
        vm.reg_write(a.UC_ARM_REG_R0,obj);vm.reg_write(a.UC_ARM_REG_R1,0)
        run(0x1828a4)
        require(calls==['invalidate','gen','bind','upload'],calls)
        require([word(obj+4*i) for i in range(6)]==[6,w,h,0,flags|64,113],'publication')
        require(not live and not streams and word(0x532fcc)==0,'upload cleanup')
        return captured[0],dict(count)
    for j,v in enumerate([src,len(png),stack+32,stack+36]): vm.reg_write(a.UC_ARM_REG_R0+j,v)
    put(stack,policy)
    run(0x18a24c)
    result=vm.reg_read(a.UC_ARM_REG_R0)
    require((word(stack+32),word(stack+36))==(w,h) and live.get(result)==w*h*4,'dimensions/allocation')
    require(count['png_read_image']==1 and count['png_read_row']==h,'libpng execution')
    output=buf(result,w*h*4)
    run(0x18a518)
    require(not live and not streams and word(0x532fcc)==0,('cleanup',live,count))
    return output,dict(count)


if __name__=='__main__':
    apk=Path(sys.argv[1]).read_bytes(); require(sha(apk)==APK,'APK')
    with zipfile.ZipFile(io.BytesIO(apk)) as z:
        so=z.read('lib/armeabi-v7a/libyoyo.so');game=z.read('assets/game.droid')
    for i,w,h,flag,png in reversed(list(textures(game))):
        pixels,counts=decode(so,png,w,h,flag&1)
        at_gl,_=decode(so,png,w,h,flag&1,True)
        require(pixels==at_gl,'GL handoff')
        print(i,sha(pixels),counts,flush=True)
