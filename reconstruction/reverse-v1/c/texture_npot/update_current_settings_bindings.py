#!/data/data/com.termux/files/usr/bin/python3
"""Static PIC/GOT binding audit for UpdateCurrentTextureSettings @ 0x180ed4 (196B)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from elftools.elf.elffile import ELFFile

ORACLE = Path("/data/data/com.termux/files/home/cally-oracle/libyoyo.so")
PINNED_SHA256 = "3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a"
TARGET_VA = 0x180ED4
TARGET_SIZE = 196


def main() -> None:
    raw = ORACLE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != PINNED_SHA256:
        raise SystemExit(f"image sha256 mismatch: {digest}")
    with ORACLE.open("rb") as fh:
        elf = ELFFile(fh)
        segs = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]

        def va2off(va: int) -> int:
            for s in segs:
                if s["p_vaddr"] <= va < s["p_vaddr"] + s["p_filesz"]:
                    return s["p_offset"] + (va - s["p_vaddr"])
            raise ValueError(hex(va))

        def word(va: int) -> int:
            off = va2off(va)
            return int.from_bytes(raw[off:off + 4], "little")

        dynsym = elf.get_section_by_name(".dynsym")
        target = dynsym.get_symbol_by_name("_Z28UpdateCurrentTextureSettingsi") or []
        if len(target) != 1 or int(target[0]["st_value"]) != TARGET_VA or int(target[0]["st_size"]) != TARGET_SIZE:
            raise SystemExit("target symbol identity mismatch")

        pic_anchor = 0x180EEC + word(0x180F80)  # 0x180ee4: add r4, pc, r4 (PC = 0x180eec)
        slots = []
        for insn, pool, role in (
            ("0x180ee0", 0x180F84, "backend_mode_ptr (deref: !=0 skip pre-checks; ==1 enable stage switch)"),
            ("0x180ef8 / 0x180f64", 0x180F88, "per-stage pointer array base (slot0 !=0 gate; arr[stage] !=0 gate)"),
            ("0x180f0c", 0x180F8C, "pre-settings gate scalar (!=0 required when backend_mode==0)"),
            ("0x180f30", 0x180F90, "cached active-stage scalar pointer (glActiveTexture writes/reads)"),
            ("0x180f44", 0x180F94, "FuncPtr_glActiveTexture storage slot"),
        ):
            disp = word(pool)
            got_slot = (pic_anchor + disp) & 0xFFFFFFFF
            resolved = word(got_slot)
            names = sorted({s.name for s in dynsym.iter_symbols()
                            if s["st_value"] == resolved and int(s["st_size"]) > 0})
            slots.append({"instruction": insn, "pool": hex(pool), "disp": hex(disp),
                          "got_slot_va": hex(got_slot), "resolved_va": hex(resolved),
                          "symbols": names, "role": role})
        print(json.dumps({
            "elf_sha256": digest,
            "target": {"symbol": "_Z28UpdateCurrentTextureSettingsi", "va": hex(TARGET_VA), "size": TARGET_SIZE},
            "pic_anchor": hex(pic_anchor),
            "slots": slots,
            "direct_edges": [
                {"site": "0x180f20", "kind": "BL", "target": "_Z26_SetCurrentTextureSettingsv@0x180b28"},
                {"site": "0x180f5c", "kind": "BLX", "target": "FuncPtr_glActiveTexture(0x84c0 + stage)"},
                {"site": "0x180f7c", "kind": "B (tail)", "target": "_Z26_SetCurrentTextureSettingsv@0x180b28"},
            ],
        }, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
