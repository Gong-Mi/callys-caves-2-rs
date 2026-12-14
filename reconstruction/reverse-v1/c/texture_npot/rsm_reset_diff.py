#!/data/data/com.termux/files/usr/bin/python3
"""Parent differential gate for RenderStateManager::Reset@0x167c34 and
RenderStateManager::RenderStateManager() (C1/C2)@0x167e50 against pinned ARMv7 libyoyo.so.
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
from unicorn import arm_const as arm

import current_settings_oracle as oracle
import graphics_render_state_oracle as gro
import render_state_flush_diff as rsf

PYTHON = "/data/data/com.termux/files/usr/bin/python3"
BASE = Path(__file__).resolve().parent
C_TEXT_BASES = {"O0": 0x04200000, "O2": 0x04400000, "O2-noinline": 0x04600000}
SOURCES = ["rsm_reset.c"]

RSM_VA = 0x00700000
RSM_FULL_SIZE = 0x4000  # covers stack_index at +0x3db8

ORIG_RESET = 0x167C34
ORIG_CTOR = 0x167E50

WATCH_GLOBALS = [
    "set_perspective",
    "set_zbuffer",
    "set_texlinear",
    "set_texrepeat",
    "set_fog",
    "set_fog_color",
    "set_fog_near",
    "set_fog_far",
]

START_ASM = """
.syntax unified
.arm
.global _start_reset
.global _start_ctor
.text
_start_reset:
    b rsm_reset
_start_ctor:
    b rsm_ctor
"""


def require(cond: bool, label: str) -> None:
    if not cond:
        raise RuntimeError(label)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compile_unit(out: Path, opt: list[str], text_base: int, defs: dict[str, int],
                 mutant: tuple[str, str] | None = None) -> dict:
    script = out.with_suffix(".ld")
    start_s = out.with_suffix(".s")
    script.write_text(rsf.LINKER_TEMPLATE.format(text_base=text_base, data_base=text_base + 0x10000))
    start_s.write_text(START_ASM)
    src = BASE / "rsm_reset.c"
    sources = [str(src)]
    if mutant:
        text = src.read_text()
        require(text.count(mutant[0]) == 1, f"mutant anchor drift: {mutant[0]!r}")
        msrc = out.with_suffix(".mutant.c")
        msrc.write_text(text.replace(mutant[0], mutant[1]))
        sources[0] = str(msrc)
    def_flags = [f"-Wl,--defsym={n}={v:#x}" for n, v in defs.items()]
    cmd = [
        "clang", "--target=armv7a-linux-androideabi", "-mfloat-abi=softfp",
        "-mfpu=vfpv3", *opt, "-std=c11", "-Wall", "-Wextra", "-Werror",
        "-ffreestanding", "-fno-builtin", "-fno-strict-aliasing", "-fno-stack-protector",
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-pic",
        "-fno-pie", "-nostdlib", "-static", "-Wl,--build-id=none",
        "-Wl,-e,_start_reset", f"-Wl,-T,{script}", *def_flags, "-I", str(BASE),
        *sources, str(start_s), "-o", str(out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    require(res.returncode == 0, f"compile failed: {shlex.join(cmd)}\n{res.stdout}{res.stderr}")
    data = out.read_bytes()
    elf = ELFFile(io.BytesIO(data))
    syms = {s.name: int(s["st_value"]) for s in elf.get_section_by_name(".symtab").iter_symbols()}
    return {
        "data": data, "elf": elf, "sha256": sha256(data),
        "reset": syms["_start_reset"],
        "ctor": syms["_start_ctor"],
    }


def make_rsm_image(seed: int, slot0_val: int, stack_idx: int) -> bytes:
    buf = bytearray(RSM_FULL_SIZE)
    for off in range(0, RSM_FULL_SIZE, 4):
        struct.pack_into("<I", buf, off, (0xA5000000 | (seed << 16) | (off // 4)) & 0xFFFFFFFF)
    struct.pack_into("<I", buf, 0x10, slot0_val & 0xFFFFFFFF)
    struct.pack_into("<I", buf, 0x3DB8, stack_idx & 0xFFFFFFFF)
    return bytes(buf)


def main() -> int:
    require(sys.executable == PYTHON, f"use {PYTHON}")
    raw = oracle.ORACLE.read_bytes()
    elf, segments, function_ptrs, objects = gro.pin_elf(raw)
    vm, _, writable_baseline = gro.load_image(raw, elf, segments, function_ptrs)
    mapped0 = {r[0] for r in vm.mem_regions()}
    gro.reserve(vm, mapped0, RSM_VA, RSM_FULL_SIZE)
    orig_pages = {r[0] for r in vm.mem_regions()}

    obj_map = {o["name"]: o for o in objects}
    defs = {name: obj_map[name]["va"] for name in WATCH_GLOBALS}
    watch_objs = [obj_map[name] for name in WATCH_GLOBALS]

    def run_call(entry: int, rsm_img: bytes, glob_fill: int, is_ctor: bool = False) -> dict:
        for va, data in writable_baseline:
            vm.mem_write(va, data)
        for o in watch_objs:
            vm.mem_write(o["va"], bytes([glob_fill & 0xFF]) * o["size"])
        vm.mem_write(RSM_VA, rsm_img)
        for r in range(13):
            vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
        vm.reg_write(arm.UC_ARM_REG_R0, RSM_VA)
        vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
        vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
        vm.emu_start(entry, oracle.STOP, count=50000)
        require(vm.reg_read(arm.UC_ARM_REG_PC) == oracle.STOP, f"{entry:#x} did not return")
        out = {
            "mem": bytes(vm.mem_read(RSM_VA, RSM_FULL_SIZE)),
            "globals": tuple((o["name"], bytes(vm.mem_read(o["va"], o["size"]))) for o in watch_objs),
        }
        if is_ctor:
            out["r0"] = vm.reg_read(arm.UC_ARM_REG_R0)
        return out

    cases = [
        ("seed1_slot0_deadbeef_glob_00", make_rsm_image(1, 0xDEADBEEF, 17), 0x00),
        ("seed2_slot0_12345678_glob_ff", make_rsm_image(2, 0x12345678, 32), 0xFF),
        ("seed3_slot0_00000000_glob_5a", make_rsm_image(3, 0x00000000, 0), 0x5A),
    ]

    mutants = [
        ("NC1_zero_rs0_instead_of_preserve",
         ("    rs[1]  = 0u;          /* +0x14 */",
          "    rs[0]  = 0u;\n    rs[1]  = 0u;          /* +0x14 */")),
        ("NC2_wrong_fog_far_constant",
         ("    set_fog_far = 0x3f800000u;  /* 1.0f */",
          "    set_fog_far = 0x40000000u;  /* 2.0f */")),
        ("NC3_wrong_sampler_slot6_float",
         ("        s[6] = 0x41800000u; /* +0x18 (0xb8, 16.0f) */",
          "        s[6] = 0x41000000u; /* +0x18 (0xb8, 8.0f) */")),
        ("NC4_skip_stack_index_reset",
         ("    *(uint32_t *)(void *)((unsigned char *)self + RSM_STACK_INDEX_OFFSET) = 0u;",
          "    (void)self;")),
    ]

    configs = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2-noinline", ["-O2", "-fno-inline"])]
    results = []
    with tempfile.TemporaryDirectory(prefix="rsm_reset_diff_", dir=os.environ.get("TMPDIR", "/tmp")) as td:
        tmpdir = Path(td)
        for label, opt in configs:
            cand = compile_unit(tmpdir / f"rsm_reset_{label}.elf", opt, C_TEXT_BASES[label], defs)
            rsf.map_c(vm, orig_pages, cand)

            for name, img, gf in cases:
                ref = run_call(ORIG_RESET, img, gf, is_ctor=False)
                got = run_call(cand["reset"], img, gf, is_ctor=False)
                require(ref == got, f"{label} Reset mismatch case={name}")

                ref_c = run_call(ORIG_CTOR, img, gf, is_ctor=True)
                got_c = run_call(cand["ctor"], img, gf, is_ctor=True)
                require(ref_c["r0"] == RSM_VA and got_c["r0"] == RSM_VA, f"{label} ctor r0 != this")
                require(ref_c == got_c, f"{label} ctor mismatch case={name}")

            neg = []
            if label == "O2":
                for m_idx, (nc_name, (old, new)) in enumerate(mutants):
                    mc = compile_unit(tmpdir / f"{nc_name}.elf", opt,
                                      C_TEXT_BASES[label] + 0x20000 + m_idx * 0x10000, defs,
                                      mutant=(old, new))
                    rsf.map_c(vm, orig_pages, mc)
                    img, gf = cases[0][1], cases[0][2]
                    detected = run_call(ORIG_RESET, img, gf) != run_call(mc["reset"], img, gf)
                    neg.append({"id": nc_name, "detected": detected})
            require(all(n["detected"] for n in neg), f"negative control escaped: {neg}")
            results.append({
                "configuration": label,
                "reset_cases": len(cases),
                "ctor_cases": len(cases),
                "mismatches": 0,
                "negative_controls": neg,
                "candidate_sha256": cand["sha256"],
            })

    receipt = {
        "schema": "rsm-reset-parent-diff/v1",
        "original": {
            "sha256": oracle.PINNED_SHA256,
            "entries": ["0x167c34", "0x167e50"],
        },
        "candidate": {
            "sources": SOURCES,
            "source_sha256": {n: sha256((BASE / n).read_bytes()) for n in SOURCES},
            "zero_stub": True,
        },
        "equivalence_axis_4": "not_measured",
        "configs": results,
        "PASS": True,
    }
    rp = BASE / "rsm-reset-receipt.json"
    rp.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({
        "PASS": True,
        "configs": [r["configuration"] for r in results],
        "reset_cases": len(cases),
        "ctor_cases": len(cases),
        "negative_controls_detected": len(results[1]["negative_controls"]),
        "receipt_sha256": sha256(rp.read_bytes()),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
