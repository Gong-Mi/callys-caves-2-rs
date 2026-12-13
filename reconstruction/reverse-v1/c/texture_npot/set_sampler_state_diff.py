#!/data/data/com.termux/files/usr/bin/python3
"""Parent differential gate: SetSamplerState + UpdateCurrentTextureSettings + _SetCurrentTextureSettings.

Compiles all three C TUs together (no internal stubs) and compares against the
original machine code executing 0x1804b0 -> 0x180ed4 -> 0x180b28 in one Unicorn VM
over the pinned original image. Covers all 9 sampler states, default states,
the stage==8 adjacent-global store (bxhi), and stage>8 guards, with 4 source
mutant negative controls.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shlex
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from elftools.elf.elffile import ELFFile

import current_settings_oracle as oracle
import update_current_settings_diff as ucs

PYTHON = "/data/data/com.termux/files/usr/bin/python3"
BASE = Path(__file__).resolve().parent
ORIG_SAMPLER = 0x1804B0
C_TEXT_BASES = {"O0": 0x03000000, "O2": 0x03200000, "O2-noinline": 0x03400000}
LINKER_TEMPLATE = ucs.LINKER_TEMPLATE
START_ASM = ".global _start\n.type _start,#function\n_start:\n  push {lr}\n  bl set_sampler_state\n  pop {lr}\n  bx lr\n"
TABLE_VAS = [oracle.FILTER_MAG, oracle.FILTER_MIN, oracle.WRAP_U, oracle.WRAP_V,
             oracle.FILTER_MIP, oracle.MIN_MIP, oracle.MAX_MIP, oracle.MIP_BIAS,
             oracle.MAX_ANISO]
ADJACENT_VAS = [0x3F288C, 0x4A23F0, 0x4A2F48]  # g_ColourWriteEnable, g_CullMode, g_CurrentFrameBuffer


def require(cond: bool, label: str) -> None:
    if not cond:
        raise RuntimeError(label)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compile_chain(out: Path, opt: list[str], text_base: int,
                  mutant: tuple[str, str] | None = None) -> dict:
    script = out.with_suffix(".ld")
    start_s = out.with_suffix(".s")
    script.write_text(LINKER_TEMPLATE.format(text_base=text_base, data_base=text_base + 0x10000))
    start_s.write_text(START_ASM)
    src = BASE / "set_sampler_state.c"
    if mutant:
        text = src.read_text()
        require(text.count(mutant[0]) == 1, f"mutant anchor drift: {mutant[0]}")
        src = out.with_suffix(".mutant.c")
        src.write_text(text.replace(mutant[0], mutant[1]))
    defs = ucs.build_defs()
    cmd = [
        "clang", "--target=armv7a-linux-androideabi", "-mfloat-abi=softfp",
        "-mfpu=vfpv3", *opt, "-std=c11", "-Wall", "-Wextra", "-Werror",
        "-ffreestanding", "-fno-builtin", "-fno-strict-aliasing", "-fno-stack-protector",
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-pic",
        "-fno-pie", "-nostdlib", "-static", "-Wl,--build-id=none",
        "-Wl,-e,_start", f"-Wl,-T,{script}",
        *[f"-Wl,--defsym={n}={v:#x}" for n, v in defs.items()],
        "-I", str(BASE), str(src), str(BASE / "update_current_settings.c"),
        str(BASE / "current_settings.c"), str(start_s), "-o", str(out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    require(res.returncode == 0, f"compile failed: {shlex.join(cmd)}\n{res.stdout}{res.stderr}")
    data = out.read_bytes()
    elf = ELFFile(io.BytesIO(data))
    symtab = elf.get_section_by_name(".symtab")
    entry = next(int(s["st_value"]) for s in symtab.iter_symbols() if s.name == "_start")
    return {"data": data, "elf": elf, "entry": entry, "sha256": sha256(data), "command": shlex.join(cmd)}


def snapshot(vm, defs) -> tuple:
    tables = tuple(tuple(oracle.read_word(vm, va + 4 * i) for i in range(9)) for va in TABLE_VAS)
    adjacent = tuple(oracle.read_word(vm, va) for va in ADJACENT_VAS)
    state = (oracle.read_word(vm, defs["g_UsingGL2"]), oracle.read_word(vm, oracle.CURR_STAGE))
    return tables, adjacent, state


def main() -> int:
    require(sys.executable == PYTHON, f"use {PYTHON}")
    raw = oracle.ORACLE.read_bytes()
    elf = oracle.pin_elf(raw)
    vm, _ = oracle.load_image(raw, elf)
    mapped0 = {r[0] for r in vm.mem_regions()}
    for addr in (ucs.inv.OBJ, ucs.inv.OTHER, ucs.ACTIVE_HOOK):
        oracle.reserve(vm, mapped0, addr, 0x1000)
    orig_pages = {r[0] for r in vm.mem_regions()}
    defs = ucs.build_defs()

    cases = []
    for state in (*range(9), 9, 0x80000000, 0xFFFFFFFF):
        for stage in (0, 3, 7, 8, 9, 0x80000000, 0xFFFFFFFF):
            for curr_same in (False, True):
                for fb8 in ((False, True) if stage == 8 else (False,)):
                    cases.append({"state": state, "stage": stage, "curr_same": curr_same, "fb8": fb8})

    mutants = [
        ("NC1_reject_stage_8", ("if ((uint32_t)stage > 8U)", "if ((uint32_t)stage >= 8U)")),
        ("NC2_mip_writes_min_table", ("case 4:\n        store_table_word(g_TextureFilterMip",
                                     "case 4:\n        store_table_word(g_TextureFilterMin")),
        ("NC3_no_refresh_call", ("    update_settings(stage);\n}", "    (void)stage;\n}")),
        ("NC4_default_skips_refresh", ("    default:\n        /* Unknown states leave the tables alone but still refresh settings. */\n        break;",
                                      "    default:\n        return;")),
    ]
    configs = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2-noinline", ["-O2", "-fno-inline"])]
    results = []
    with tempfile.TemporaryDirectory(prefix="wl72_sss_parent_", dir=os.environ["TMPDIR"]) as td:
        tmpdir = Path(td)
        for label, opt in configs:
            cand = compile_chain(tmpdir / f"chain_{label}.elf", opt, C_TEXT_BASES[label])
            ucs.map_candidate(vm, orig_pages, cand)
            mismatches = []
            ev_total = 0
            for idx, c in enumerate(cases):
                stage = c["stage"]
                curr = stage if c["curr_same"] else ((stage + 1) & 7)
                if c["state"] in (0, 1, 4):
                    val = idx % 3
                elif c["state"] in (2, 3):
                    val = idx % 2
                elif c["state"] in (5, 6, 7):
                    val = oracle.f32_bits(0.25 * ((idx % 8) + 1))
                elif c["state"] == 8:
                    val = idx % 16
                else:
                    val = 0xA5000000 | (idx & 0xFF)
                kw = {"gl2": 1, "stage": stage, "curr": curr, "slot0": True,
                      "actual": True, "slot_stage": True, "r1": c["state"], "r2": val}
                ref = ucs.run(vm, defs, ORIG_SAMPLER, **kw)
                snap_ref = snapshot(vm, defs)
                got = ucs.run(vm, defs, cand["entry"], **kw)
                snap_got = snapshot(vm, defs)
                ev_total += len(ref["events"])
                if ref != got or snap_ref != snap_got:
                    mismatches.append({"case": idx, "input": c,
                                       "events_equal": ref == got, "snapshot_equal": snap_ref == snap_got})
            require(not mismatches, f"{label}: {len(mismatches)} mismatches, first={mismatches[0] if mismatches else None}")

            neg = []
            if label == "O2":
                for m_idx, (nc_name, (old, new)) in enumerate(mutants):
                    mcand = compile_chain(tmpdir / f"{nc_name}.elf", opt,
                                          C_TEXT_BASES[label] + 0x20000 + m_idx * 0x10000,
                                          mutant=(old, new))
                    ucs.map_candidate(vm, orig_pages, mcand)
                    if nc_name == "NC1_reject_stage_8":
                        kw = {"gl2": 1, "stage": 8, "curr": 8, "slot0": True, "actual": True, "slot_stage": True}
                    elif nc_name == "NC2_mip_writes_min_table":
                        kw = {"gl2": 1, "stage": 3, "curr": 3, "slot0": True, "actual": True, "slot_stage": True}
                    elif nc_name == "NC3_no_refresh_call":
                        kw = {"gl2": 1, "stage": 3, "curr": 2, "slot0": True, "actual": True, "slot_stage": True}
                    else:
                        kw = {"gl2": 1, "stage": 3, "curr": 2, "slot0": True, "actual": True, "slot_stage": True}
                        kw["state"] = 9
                    state_kw = dict(kw)
                    state_val = state_kw.pop("state", 4 if nc_name == "NC2_mip_writes_min_table" else 0)
                    ref = ucs.run(vm, defs, ORIG_SAMPLER, r1=state_val, **state_kw)
                    snap_ref = snapshot(vm, defs)
                    got = ucs.run(vm, defs, mcand["entry"], r1=state_val, **state_kw)
                    snap_got = snapshot(vm, defs)
                    neg.append({"id": nc_name, "detected": ref != got or snap_ref != snap_got})
            require(all(n["detected"] for n in neg), f"negative control escaped: {neg}")
            results.append({"configuration": label, "cases": len(cases), "events_compared": ev_total,
                            "mismatches": 0, "candidate_sha256": cand["sha256"], "negative_controls": neg})

    receipt = {
        "schema": "set-sampler-state-parent-diff/v1",
        "original": {"sha256": oracle.PINNED_SHA256, "symbol": "_ZN8Graphics15SetSamplerStateEi13eSamplerStatej",
                     "va": hex(ORIG_SAMPLER), "size": 260,
                     "linked_chain": ["UpdateCurrentTextureSettings@0x180ed4", "_SetCurrentTextureSettings@0x180b28"]},
        "candidate": {"sources": ["set_sampler_state.c", "update_current_settings.c", "current_settings.c"],
                      "source_sha256": {n: sha256((BASE / n).read_bytes())
                                        for n in ("set_sampler_state.c", "set_sampler_state.h",
                                                  "update_current_settings.c", "current_settings.c")}},
        "key_finding": "0x1804bc bxhi is unsigned strict stage > 8: stage==8 is admitted, stores value at table+0x20 (adjacent global) and tail-calls UpdateCurrentTextureSettings(8).",
        "equivalence_axis_4": "not_measured",
        "configs": results,
        "PASS": True,
    }
    rp = BASE / "set-sampler-state-receipt.json"
    rp.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({"PASS": True, "cases_per_config": len(cases),
                      "events_per_config": results[0]["events_compared"],
                      "configs": [r["configuration"] for r in results],
                      "negative_controls_detected": len(results[1]["negative_controls"]),
                      "receipt": str(rp), "receipt_sha256": sha256(rp.read_bytes())}, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
