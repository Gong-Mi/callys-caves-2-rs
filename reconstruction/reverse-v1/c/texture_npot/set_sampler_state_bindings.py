#!/data/data/com.termux/files/usr/bin/python3
"""Static PIC/GOT binding audit for Graphics::SetSamplerState @ 0x1804b0 (244B)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from elftools.elf.elffile import ELFFile

ORACLE = Path("/data/data/com.termux/files/home/cally-oracle/libyoyo.so")
PINNED_SHA256 = "3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a"


def main() -> None:
    raw = ORACLE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != PINNED_SHA256:
        raise SystemExit(f"image sha256 mismatch: {digest}")
    with ORACLE.open("rb") as fh:
        elf = ELFFile(fh)
        segs = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]

        def word(va: int) -> int:
            for s in segs:
                if s["p_vaddr"] <= va < s["p_vaddr"] + s["p_filesz"]:
                    off = s["p_offset"] + (va - s["p_vaddr"])
                    return int.from_bytes(raw[off:off + 4], "little")
            raise ValueError(hex(va))

        dynsym = elf.get_section_by_name(".dynsym")
        sym = dynsym.get_symbol_by_name("_ZN8Graphics15SetSamplerStateEi13eSamplerStatej") or []
        if len(sym) != 1 or int(sym[0]["st_value"]) != 0x1804B0 or int(sym[0]["st_size"]) != 260:
            raise SystemExit("target symbol identity mismatch")

        pic_anchor = 0x1804C0 + word(0x18058C)  # 0x1804b8: add r3, pc, r3 (PC = 0x1804c0)
        # Jump table at 0x1804c8: index r1 (0..8) -> branch at 0x1804c8 + 4 + 4*r1
        cases = []
        for idx in range(9):
            br_va = 0x1804CC + 4 * idx
            insn = word(br_va)
            # ARM B: cond=1110, 1010, imm24 signed << 2; target = br_va + 8 + (sign_extend(imm24)<<2)
            imm24 = insn & 0x00FFFFFF
            if imm24 & 0x800000:
                imm24 -= 0x1000000
            target = br_va + 8 + (imm24 << 2)
            if target == 0x1804FC:
                cases.append({"state_index": idx, "branch_va": hex(br_va), "body_va": hex(target),
                              "pool": None, "got_slot_va": None, "table_va": None,
                              "table_symbols": ["<none: direct tail call>"]})
                continue
            insn = word(target)  # ldr r1, [pc, #imm12]
            pool = target + 8 + (insn & 0xFFF)
            disp = word(pool)
            got_slot = (pic_anchor + disp) & 0xFFFFFFFF
            resolved = word(got_slot)
            names = sorted({s.name for s in dynsym.iter_symbols()
                            if s["st_value"] == resolved and int(s["st_size"]) > 0})
            cases.append({"state_index": idx, "branch_va": hex(br_va), "body_va": hex(target),
                          "pool": hex(pool), "got_slot_va": hex(got_slot),
                          "table_va": hex(resolved), "table_symbols": names})
        print(json.dumps({
            "elf_sha256": digest,
            "target": {"symbol": "_ZN8Graphics15SetSamplerStateEi13eSamplerStatej", "va": "0x1804b0", "size": 260},
            "pic_anchor": hex(pic_anchor),
            "guards": ["if ((uint32_t)stage > 7) return;", "if ((uint32_t)state > 8) return;"],
            "tail_call": "0x1804fc B -> UpdateCurrentTextureSettings(stage)@0x180ed4",
            "cases": cases,
        }, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
