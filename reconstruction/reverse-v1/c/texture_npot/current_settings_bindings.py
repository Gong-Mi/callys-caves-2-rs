"""Static PIC-global and call-site ledger for ARMv7 _SetCurrentTextureSettings.

Read-only evidence consumer; does not load, execute, emulate, or modify the ELF.
Run from this directory:
  /data/data/com.termux/files/usr/bin/python3 -B current_settings_bindings.py
Requires pyelftools. Emits JSON; all ELF addresses are link-time VAs.
"""
from __future__ import annotations

import hashlib
import io
import json
import struct
from pathlib import Path

from elftools.elf.elffile import ELFFile

SO = Path.home() / "cally-oracle/libyoyo.so"
PINNED_SHA256 = "3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a"
FUNCTION = 0x180B28
FUNCTION_SIZE = 940

# Each pool word below is decoded by the ARM PC rule used by `ldr [pc,#imm]`:
# PC = instruction VA + 8; the loaded value is then added to r4, which is the
# PIC/GOT anchor established by 0x180b3c. The resulting address is a GOT slot.
POOL_REFS = {
    0x180B34: (0x180E80, "r4 PIC/GOT anchor displacement"),
    0x180B38: (0x180E84, "render-state index-table slot displacement"),
    0x180B40: (0x180E88, "texture-info table slot displacement"),
    0x180B44: (0x180E8C, "texture sampler-state table slot displacement"),
    0x180B50: (0x180E90, "current texture-index pointer slot displacement"),
    0x180B8C: (0x180E94, "active-texture function-pointer slot displacement"),
    0x180B94: (0x180E98, "texture bind function-pointer slot displacement"),
    0x180BCC: (0x180E9C, "minification-filter table slot displacement"),
    0x180C44: (0x180EA0, "mipmap-filter table slot displacement"),
    0x180C4C: (0x180EA4, "sampler-state data pointer slot displacement"),
    0x180CC4: (0x180EA8, "LOD-bias extension support byte slot displacement"),
    0x180CD8: (0x180EAC, "LOD-bias support byte slot displacement"),
    0x180CEC: (0x180EB0, "anisotropy support byte slot displacement"),
    0x180D14: (0x180EB4, "anisotropy parameter table slot displacement"),
    0x180D1C: (0x180EB8, "maximum anisotropy table slot displacement"),
    0x180D50: (0x180EBC, "LOD-bias enable byte slot displacement"),
    0x180D64: (0x180EC0, "LOD-minimum table slot displacement"),
    0x180D88: (0x180EC4, "LOD-maximum table slot displacement"),
    0x180DB0: (0x180EC8, "LOD-bias table slot displacement"),
    0x180DF0: (0x180ED0, "texture-parameter function-pointer slot displacement"),
}

# These per-texture arrays are named and bounded by exact STT_OBJECT symbols.
ARRAYS = {
    "g_TextureFilterMin": (0x003F284C, 32),
    "g_TextureFilterMag": (0x003F286C, 32),
    "g_TextureFilterMip": (0x003F282C, 32),
    "g_TextureMaxAniso": (0x003F27AC, 32),
    "g_TextureMaxMip": (0x003F27CC, 32),
    "g_TextureWrapModeU": (0x003F280C, 32),
    "g_TextureWrapModeV": (0x003F27EC, 32),
    "g_TextureMipBias": (0x004A23B0, 32),
    "g_TextureMinMip": (0x004A23D0, 32),
}


def file_offset(elf: ELFFile, va: int, size: int = 4) -> int:
    for seg in elf.iter_segments():
        if seg["p_type"] == "PT_LOAD":
            lo, hi = int(seg["p_vaddr"]), int(seg["p_vaddr"]) + int(seg["p_filesz"])
            if lo <= va and va + size <= hi:
                return int(seg["p_offset"]) + va - lo
    raise ValueError(f"VA 0x{va:x} is not backed by a PT_LOAD file range")


def u32(raw: bytes, elf: ELFFile, va: int) -> int:
    return struct.unpack_from("<I", raw, file_offset(elf, va))[0]


def main() -> dict:
    raw = SO.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != PINNED_SHA256:
        raise SystemExit(f"pinned ELF SHA-256 mismatch: {digest}")
    elf = ELFFile(io.BytesIO(raw))
    if elf.elfclass != 32 or elf.header["e_machine"] != "EM_ARM":
        raise SystemExit("expected pinned ELF32/ARM image")

    symtab = elf.get_section_by_name(".dynsym")
    if symtab is None:
        raise SystemExit("missing .dynsym")
    symbols = {}
    for sym in symtab.iter_symbols():
        if sym.name:
            symbols.setdefault((int(sym["st_value"]), sym["st_info"]["type"]), []).append(sym.name)
    target = [s for s in symtab.iter_symbols()
              if s.name == "_Z26_SetCurrentTextureSettingsv"]
    if len(target) != 1 or int(target[0]["st_value"]) != FUNCTION or int(target[0]["st_size"]) != FUNCTION_SIZE:
        raise SystemExit("target dynsym identity/address/size mismatch")

    # Resolve each slot value using the ELF's own REL addend / symbol entry.
    relocs = {}
    for section in elf.iter_sections():
        if section.header["sh_type"] not in ("SHT_REL", "SHT_RELA"):
            continue
        linked = elf.get_section(section.header["sh_link"])
        for rel in section.iter_relocations():
            sym = linked.get_symbol(rel["r_info_sym"]) if rel["r_info_sym"] else None
            sym_value = int(sym["st_value"]) if sym else 0
            relocs[int(rel["r_offset"])] = {
                "type": rel.entry["r_info_type"],
                "addend": int(rel.entry.get("r_addend", 0)),
                "symbol_value": sym_value,
                "symbol": sym.name if sym else "",
            }

    bindings = []
    for insn, (pool, purpose) in POOL_REFS.items():
        word = u32(raw, elf, insn)
        if (word & 0x0F7F0000) != 0x051F0000:  # LDR (immediate), Rn=PC, U=1
            raise SystemExit(f"expected ARM LDR literal at 0x{insn:x}: 0x{word:08x}")
        imm = word & 0xFFF
        target_pool = insn + 8 + imm
        if target_pool != pool:
            raise SystemExit(f"literal target mismatch at 0x{insn:x}: 0x{target_pool:x}")
        delta = u32(raw, elf, pool)
        # This one literal is consumed by `add lr,pc,lr` at 0x180c58,
        # not added to r4; ARM PC is 0x180c60 at that instruction.
        if insn == 0x180C4C:
            data_va = (0x180C58 + 8 + delta) & 0xFFFFFFFF
            bindings.append({"instruction": hex(insn), "pool": hex(pool), "purpose": purpose,
                             "literal": hex(delta), "resolved_data_va": hex(data_va),
                             "file_backed": any(int(s["p_vaddr"]) <= data_va < int(s["p_vaddr"]) + int(s["p_filesz"])
                                                for s in elf.iter_segments() if s["p_type"] == "PT_LOAD")})
            continue
        # PC+8 resolves the anchor; the first `ldr r6,[r4,r2]` loads it.
        if insn == 0x180B34:
            anchor = (0x180B3C + 8 + delta) & 0xFFFFFFFF
            bindings.append({"instruction": hex(insn), "pool": hex(pool), "purpose": purpose,
                             "literal": hex(delta), "pic_anchor": hex(anchor),
                             "anchor_file_word": hex(u32(raw, elf, anchor)),
                             "binding": "ARM PC+8 anchor plus literal; fetched by [r4,r2]"})
            continue
        # Remaining references are signed displacements from that anchor.
        anchor = 0x003F1C58
        slot = (anchor + delta) & 0xFFFFFFFF
        if not (0x003E0000 <= slot < 0x00400000):
            raise SystemExit(f"slot outside expected .got/.data mapping at 0x{insn:x}: 0x{slot:x}")
        slot_names = symbols.get((slot, "STT_OBJECT"), [])
        slot_file = file_offset(elf, slot)
        relocation = relocs.get(slot)
        if relocation:
            if relocation["type"] == 23:  # R_ARM_RELATIVE; implicit addend in REL slot
                ptr = (relocation["addend"] or u32(raw, elf, slot)) & 0xFFFFFFFF
                resolved_by = "R_ARM_RELATIVE/REL addend"
            else:
                ptr = (relocation["symbol_value"] + relocation["addend"]) & 0xFFFFFFFF
                resolved_by = f"relocation type {relocation['type']}"
        else:
            ptr = u32(raw, elf, slot)
            resolved_by = "unrelocated slot word"
        ptr_names = symbols.get((ptr, "STT_OBJECT"), []) + symbols.get((ptr, "STT_FUNC"), [])
        bindings.append({"instruction": hex(insn), "pool": hex(pool), "purpose": purpose,
                         "literal": hex(delta), "got_slot_va": hex(slot),
                         "slot_symbol": slot_names or ["local GOT slot; no standalone symbol"],
                         "slot_file_offset": hex(slot_file), "relocation": relocation,
                         "resolved_value_va": hex(ptr), "resolved_symbol": ptr_names,
                         "resolved_by": resolved_by})

    # Cross-check the named data objects used by the routine: their exact
    # symbol identity, type, and size are stronger evidence than suggestive names.
    named_arrays = []
    for name, (va, size) in ARRAYS.items():
        matches = [s for s in symtab.iter_symbols() if s.name == name]
        if len(matches) != 1 or int(matches[0]["st_value"]) != va or int(matches[0]["st_size"]) != size or matches[0]["st_info"]["type"] != "STT_OBJECT":
            raise SystemExit(f"array symbol mismatch: {name}")
        named_arrays.append({"name": name, "va": hex(va), "size": size,
                             "entries_u32": size // 4})

    # Direct callsite evidence in the adjacent caller is its exact function
    # symbol/range and the observed BL at 0x180f20; its tail branch at 0x180f7c
    # is a separate edge, not another caller. ResetCurrentTextures has no edge.
    update = [s for s in symtab.iter_symbols()
              if s.name == "_Z28UpdateCurrentTextureSettingsi"]
    reset = [s for s in symtab.iter_symbols() if s.name == "_Z20ResetCurrentTexturesv"]
    return {
        "elf": str(SO), "sha256": digest, "elf_class": 32, "machine": "ARM",
        "target": {"symbol": target[0].name, "va": hex(FUNCTION),
                   "size": FUNCTION_SIZE, "binding": target[0]["st_info"]["bind"],
                   "visibility": target[0]["st_other"]["visibility"]},
        "pic_literal_pool_and_got_references": bindings,
        "named_per_texture_arrays": named_arrays,
        "callers": [
            {"symbol": update[0].name if update else None,
             "va": hex(int(update[0]["st_value"])) if update else None,
             "size": int(update[0]["st_size"]) if update else None,
             "callsite": "0x180f20 BL to 0x180b28",
             "conditional_context": "only after preceding texture-state guards; then checks current texture state and may tail-branch at 0x180f7c",
             "tail_branch": "0x180f7c B to 0x180b28 (distinct from BL)",
             "boundary": "one verified direct caller in inspected local code; not a closed whole-ELF caller census"},
            {"symbol": reset[0].name if reset else None,
             "va": hex(int(reset[0]["st_value"])) if reset else None,
             "size": int(reset[0]["st_size"]) if reset else None,
             "result": "no call or branch to target in inspected function range 0x182d50..0x182da0"}
        ],
        "limitations": [
            "This is static PIC address/callsite evidence only; no runtime relocation state or execution claimed.",
            "The weak target may be interposed/overridden at dynamic link time; this records the pinned ELF definition and local direct edge.",
            "The function contains indirect calls via loaded function-pointer slots; their runtime targets are not resolved here.",
            "The named array symbols are confirmed, but this report does not assign every table slot's semantic label from name alone."
        ]
    }


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
