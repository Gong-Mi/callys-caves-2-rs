"""Resolve pinned ARMv7 FBO literal pool and dispatch cells."""
import io,struct
from elftools.elf.elffile import ELFFile
from cross import region
from texture_info_check import pinned
from png_meta_check import arm_word


def resolve(so):
    elf=ELFFile(io.BytesIO(so));table=elf.get_section_by_name('.dynsym')
    names={s['st_value']:s.name for s in table.iter_symbols() if s['st_value']}
    base=0x1814c0+arm_word(so,0x181ab8)
    rel={0x1ad0:0x181590,0x1b30:0x181830,0x1b38:0x181854,0x1b44:0x181950}
    result={}
    for offset in range(0x1abc,0x1b58,4):
        value=arm_word(so,0x180000+offset)
        if offset in rel:
            ptr=(value+rel[offset])&0xffffffff
            result[offset]=(ptr,so[ptr:ptr+150].split(b'\0')[0].decode())
        else:
            slot=(base+value)&0xffffffff
            ptr,=struct.unpack('<I',region(elf,slot,4))
            result[offset]=(ptr,names.get(ptr,'?'))
    bind_base=0x1805cc+arm_word(so,0x180634)
    for offset in range(0x638,0x650,4):
        value=arm_word(so,0x180000+offset)
        if offset==0x64c:
            ptr=(0x180620+value)&0xffffffff
            result[offset]=(ptr,so[ptr:ptr+180].split(b'\0')[0].decode())
        else:
            ptr,=struct.unpack('<I',region(elf,(bind_base+value)&0xffffffff,4))
            result[offset]=(ptr,names.get(ptr,'?'))
    return result

if __name__=='__main__':
    for k,(ptr,name) in resolve(pinned()).items(): print(hex(k),hex(ptr),repr(name))
