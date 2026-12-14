#!/data/data/com.termux/files/usr/bin/python3
"""Parent differential gate for RenderStateManager SaveStates, RestoreStates,
and WriteStatesToBuffer against pinned ARMv7 libyoyo.so.

RestoreStates is real-linked through rsm_set_render_state (rsm_ops.c) and
rsm_set_sampler_state (render_state_flush.c). External collaborators (memcpy,
IBuffer::Write, dbg_csol->vtable[3]) are hooked identically on both arms.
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
from unicorn import UC_HOOK_CODE, arm_const as arm

import current_settings_oracle as oracle
import graphics_render_state_oracle as gro
import invalidate_texture_check as inv
import render_state_flush_diff as rsf
import update_current_settings_diff as ucs

PYTHON = "/data/data/com.termux/files/usr/bin/python3"
BASE = Path(__file__).resolve().parent
C_TEXT_BASES = {"O0": 0x03C00000, "O2": 0x03E00000, "O2-noinline": 0x04000000}
SOURCES = [
    "rsm_save_restore.c",
    "rsm_ops.c",
    "render_state_flush.c",
    "graphics_render_state.c",
    "set_sampler_state.c",
    "update_current_settings.c",
    "current_settings.c",
]

ORIG_SAVE = 0x167FCC
ORIG_RESTORE = 0x168050
ORIG_WRITE_BUF = 0x1682CC
ORIG_MEMCPY_PLT = 0x000B65BC
ORIG_IBUFFER_WRITE = 0x000CDABC
ORIG_DBG_CSOL = 0x003EB70C

RSM_BUF_SIZE = 0x8000
DBG_OBJ_VA = 0x00805000
DBG_VTBL_VA = 0x00805100
HOOK_DBG_LOG = 0x00805200

STACK_OFF = 0x3B8
STACK_STRIDE = 0x1D0
STACK_IDX_OFF = 0x3DB8

START_ASM = """
.syntax unified
.arm
.global _start_save
.global _start_restore
.global _start_write_buf
.text
_start_save:
    b rsm_save_states
_start_restore:
    b rsm_restore_states
_start_write_buf:
    b rsm_write_states_to_buffer
"""


def require(cond: bool, label: str) -> None:
    if not cond:
        raise RuntimeError(label)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_cstr(vm, va: int, limit: int = 256) -> str:
    raw = bytes(vm.mem_read(va, limit))
    end = raw.find(b"\x00")
    if end >= 0:
        raw = raw[:end]
    return raw.decode("utf-8", "replace")


def compile_chain(out: Path, opt: list[str], text_base: int, defs: dict[str, int],
                  mutant: tuple[str, str] | None = None) -> dict:
    script = out.with_suffix(".ld")
    start_s = out.with_suffix(".s")
    script.write_text(rsf.LINKER_TEMPLATE.format(text_base=text_base, data_base=text_base + 0x10000))
    start_s.write_text(START_ASM)
    src = BASE / "rsm_save_restore.c"
    sources = [str(BASE / s) for s in SOURCES]
    if mutant:
        text = src.read_text()
        require(text.count(mutant[0]) == 1, f"mutant anchor drift: {mutant[0]!r}")
        msrc = out.with_suffix(".mutant.c")
        msrc.write_text(text.replace(mutant[0], mutant[1]))
        sources[0] = str(msrc)
    def_flags = [f"-Wl,--defsym={n}={v:#x}" for n, v in defs.items()]
    def_flags += [
        "-Wl,--defsym=graphics_set_render_state=graphics_render_state",
        "-Wl,--defsym=graphics_set_sampler_state=set_sampler_state",
        f"-Wl,--defsym=memcpy={ORIG_MEMCPY_PLT:#x}",
        f"-Wl,--defsym=ibuffer_write={ORIG_IBUFFER_WRITE:#x}",
        f"-Wl,--defsym=dbg_csol={ORIG_DBG_CSOL:#x}",
    ]
    cmd = [
        "clang", "--target=armv7a-linux-androideabi", "-mfloat-abi=softfp",
        "-mfpu=vfpv3", *opt, "-std=c11", "-Wall", "-Wextra", "-Werror",
        "-ffreestanding", "-fno-builtin", "-fno-strict-aliasing", "-fno-stack-protector",
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-pic",
        "-fno-pie", "-nostdlib", "-static", "-Wl,--build-id=none",
        "-Wl,-e,_start_save", f"-Wl,-T,{script}", *def_flags, "-I", str(BASE),
        *sources, str(start_s), "-o", str(out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    require(res.returncode == 0, f"compile failed: {shlex.join(cmd)}\n{res.stdout}{res.stderr}")
    data = out.read_bytes()
    elf = ELFFile(io.BytesIO(data))
    syms = {s.name: int(s["st_value"]) for s in elf.get_section_by_name(".symtab").iter_symbols()}
    return {
        "data": data,
        "elf": elf,
        "sha256": sha256(data),
        "save": syms["_start_save"],
        "restore": syms["_start_restore"],
        "write_buf": syms["_start_write_buf"],
    }


def make_rsm_image(stack_index: int, rs0: int = 0x10000000, seed: int = 0) -> bytes:
    buf = bytearray(RSM_BUF_SIZE)
    struct.pack_into("<Q", buf, 0x000, 0x0000000000000003)  # render_state_dirty
    struct.pack_into("<Q", buf, 0x008, 0x0000000000000005)  # sampler_dirty
    for i in range(36):
        struct.pack_into("<I", buf, 0x010 + 4 * i, (0x11000000 + seed * 0x100 + i) & 0xFFFFFFFF)
    for i in range(80):
        struct.pack_into("<I", buf, 0x0A0 + 4 * i, (0x22000000 + seed * 0x100 + i) & 0xFFFFFFFF)
    struct.pack_into("<I", buf, 0x1E0, rs0 & 0xFFFFFFFF)
    for i in range(1, 36):
        struct.pack_into("<I", buf, 0x1E0 + 4 * i, (0x33000000 + seed * 0x100 + i) & 0xFFFFFFFF)
    for i in range(80):
        struct.pack_into("<I", buf, 0x270 + 4 * i, (0x44000000 + seed * 0x100 + i) & 0xFFFFFFFF)
    struct.pack_into("<Q", buf, 0x3B0, 0x0000000000000007)  # total_dirty
    for slot in range(32):
        base = STACK_OFF + slot * STACK_STRIDE
        for i in range(36):
            val = (0x55000000 + slot * 0x1000 + seed * 0x100 + i) & 0xFFFFFFFF
            struct.pack_into("<I", buf, base + 4 * i, val)
        for i in range(80):
            val = (0x66000000 + slot * 0x1000 + seed * 0x100 + i) & 0xFFFFFFFF
            struct.pack_into("<I", buf, base + 0x90 + 4 * i, val)
    struct.pack_into("<i", buf, STACK_IDX_OFF, stack_index)
    return bytes(buf)


def main() -> int:
    require(sys.executable == PYTHON, f"use {PYTHON}")
    raw = oracle.ORACLE.read_bytes()
    elf, segments, function_ptrs, objects = gro.pin_elf(raw)
    vm, _, writable_baseline = gro.load_image(raw, elf, segments, function_ptrs)
    mapped0 = {r[0] for r in vm.mem_regions()}
    gro.reserve(vm, mapped0, rsf.RSM_VA, RSM_BUF_SIZE)
    gro.reserve(vm, mapped0, DBG_OBJ_VA, 0x1000)
    orig_pages = {r[0] for r in vm.mem_regions()}

    defs = dict(ucs.build_defs(), **inv.resolve(raw))
    for obj in objects:
        defs[obj["name"]] = obj["va"]
    for item in function_ptrs:
        defs[item["name"]] = item["va"]

    def reset_globals() -> None:
        for va, data in writable_baseline:
            vm.mem_write(va, data)
        vm.mem_write(ORIG_DBG_CSOL, struct.pack("<I", DBG_OBJ_VA))
        vm.mem_write(DBG_OBJ_VA, struct.pack("<I", DBG_VTBL_VA))
        vm.mem_write(DBG_VTBL_VA + 0xC, struct.pack("<I", HOOK_DBG_LOG))
        vm.mem_write(HOOK_DBG_LOG, struct.pack("<I", 0xE12FFF1E))

    def run_call(entry: int, init_mem: bytes, r1: int = 0, write_ret: int = 0) -> dict:
        reset_globals()
        vm.mem_write(rsf.RSM_VA, init_mem)
        for r in range(13):
            vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
        vm.reg_write(arm.UC_ARM_REG_R0, rsf.RSM_VA)
        vm.reg_write(arm.UC_ARM_REG_R1, r1 & 0xFFFFFFFF)
        vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
        vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)

        logs: list[tuple[int, str]] = []
        writes: list[tuple[int, bytes, int, int]] = []
        copies: list[tuple[int, int, int]] = []

        def obs_memcpy(cpu, pc, size, ud):
            dst = cpu.reg_read(arm.UC_ARM_REG_R0)
            src = cpu.reg_read(arm.UC_ARM_REG_R1)
            n = cpu.reg_read(arm.UC_ARM_REG_R2)
            copies.append((dst, src, n))
            data = bytes(cpu.mem_read(src, n))
            cpu.mem_write(dst, data)
            cpu.reg_write(arm.UC_ARM_REG_R0, dst)
            cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))

        def obs_write(cpu, pc, size, ud):
            buf_ptr = cpu.reg_read(arm.UC_ARM_REG_R0)
            data_ptr = cpu.reg_read(arm.UC_ARM_REG_R1)
            elem_size = cpu.reg_read(arm.UC_ARM_REG_R2)
            count = cpu.reg_read(arm.UC_ARM_REG_R3)
            payload = bytes(cpu.mem_read(data_ptr, elem_size * count))
            writes.append((buf_ptr, payload, elem_size, count))
            cpu.reg_write(arm.UC_ARM_REG_R0, write_ret & 0xFFFFFFFF)
            cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))

        def obs_log(cpu, pc, size, ud):
            this_ptr = cpu.reg_read(arm.UC_ARM_REG_R0)
            msg_ptr = cpu.reg_read(arm.UC_ARM_REG_R1)
            logs.append((this_ptr, read_cstr(cpu, msg_ptr)))
            cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))

        handles = [
            vm.hook_add(UC_HOOK_CODE, obs_memcpy, begin=ORIG_MEMCPY_PLT, end=ORIG_MEMCPY_PLT),
            vm.hook_add(UC_HOOK_CODE, obs_write, begin=ORIG_IBUFFER_WRITE, end=ORIG_IBUFFER_WRITE),
            vm.hook_add(UC_HOOK_CODE, obs_log, begin=HOOK_DBG_LOG, end=HOOK_DBG_LOG),
        ]
        try:
            vm.emu_start(entry, oracle.STOP, count=200000)
        finally:
            for h in handles:
                vm.hook_del(h)
        require(vm.reg_read(arm.UC_ARM_REG_PC) == oracle.STOP, f"{entry:#x} did not return")
        return {
            "r0": vm.reg_read(arm.UC_ARM_REG_R0),
            "mem": bytes(vm.mem_read(rsf.RSM_VA, RSM_BUF_SIZE)),
            "logs": logs,
            "writes": writes,
            "copies": copies,
        }

    # Test cases
    save_cases = [
        ("idx_0", make_rsm_image(0, 0x10101010, seed=1)),
        ("idx_1", make_rsm_image(1, 0x20202020, seed=2)),
        ("idx_15", make_rsm_image(15, 0x30303030, seed=3)),
        ("idx_31_last_valid", make_rsm_image(31, 0x40404040, seed=4)),
        ("idx_32_alias_low_reload", make_rsm_image(32, 5, seed=5)),
        ("idx_32_alias_high_reload", make_rsm_image(32, 32, seed=6)),
        ("idx_neg1_alias", make_rsm_image(-1, 0x50505050, seed=7)),
    ]

    restore_cases = [
        ("idx_1", make_rsm_image(1, 0x11111111, seed=10)),
        ("idx_2", make_rsm_image(2, 0x22222222, seed=11)),
        ("idx_32_top", make_rsm_image(32, 0x33333333, seed=12)),
        ("idx_0_underflow", make_rsm_image(0, 0x44444444, seed=13)),
        ("idx_neg1_underflow", make_rsm_image(-1, 0x55555555, seed=14)),
    ]

    write_cases = [
        (0x00809000, 0, make_rsm_image(0, 0xAAAAAAAA, seed=20)),
        (0x00809100, 1, make_rsm_image(3, 0xBBBBBBBB, seed=21)),
        (0x00809200, 35, make_rsm_image(7, 0xCCCCCCCC, seed=22)),
        (0x00809300, 0xDEADBEEF, make_rsm_image(12, 0xDDDDDDDD, seed=23)),
    ]

    mutants = [
        (
            "NC1_save_overflow_off_by_one",
            (
                "    if (signed_idx <= 31) {",
                "    if (signed_idx < 31) {",
            ),
        ),
        (
            "NC2_restore_return_on_underflow",
            (
                '    if (signed_idx <= 0) {\n        rsm_dbg_log("Attempting to drop below bottom of GPU state stack\\n");\n    } else {',
                '    if (signed_idx <= 0) {\n        rsm_dbg_log("Attempting to drop below bottom of GPU state stack\\n");\n        return;\n    } else {',
            ),
        ),
        (
            "NC3_restore_skip_last_rs",
            (
                "    for (uint32_t i = 0u; i < 36u; ++i) {",
                "    for (uint32_t i = 0u; i < 35u; ++i) {",
            ),
        ),
        (
            "NC4_write_buf_start_at_zero",
            (
                "    (void)ibuffer_write(buffer, (const unsigned char *)self + 0x1e4u, 4u, 35u);",
                "    (void)ibuffer_write(buffer, (const unsigned char *)self + 0x1e0u, 4u, 35u);",
            ),
        ),
    ]

    configs = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2-noinline", ["-O2", "-fno-inline"])]
    results = []
    with tempfile.TemporaryDirectory(prefix="rsm_sr_diff_", dir=os.environ.get("TMPDIR", "/tmp")) as td:
        tmpdir = Path(td)
        for label, opt in configs:
            cand = compile_chain(tmpdir / f"rsm_sr_{label}.elf", opt, C_TEXT_BASES[label], defs)
            rsf.map_c(vm, orig_pages, cand)

            def obs_void(d: dict) -> dict:
                return {k: v for k, v in d.items() if k != "r0"}

            for name, img in save_cases:
                ref = obs_void(run_call(ORIG_SAVE, img))
                got = obs_void(run_call(cand["save"], img))
                require(ref == got, f"{label} SaveStates mismatch case={name}")

            for name, img in restore_cases:
                ref = obs_void(run_call(ORIG_RESTORE, img))
                got = obs_void(run_call(cand["restore"], img))
                require(ref == got, f"{label} RestoreStates mismatch case={name}")

            # Save -> mutate current -> Restore roundtrip
            init_rt = make_rsm_image(4, 0x77777777, seed=30)
            ref_s = obs_void(run_call(ORIG_SAVE, init_rt))
            got_s = obs_void(run_call(cand["save"], init_rt))
            require(ref_s == got_s, f"{label} roundtrip save mismatch")
            mutated = bytearray(ref_s["mem"])
            for i in range(36):
                struct.pack_into("<I", mutated, 0x1E0 + 4 * i, 0x99000000 + i)
            for i in range(80):
                struct.pack_into("<I", mutated, 0x270 + 4 * i, 0x88000000 + i)
            ref_r = obs_void(run_call(ORIG_RESTORE, bytes(mutated)))
            got_r = obs_void(run_call(cand["restore"], bytes(mutated)))
            require(ref_r == got_r, f"{label} roundtrip restore mismatch")

            for buf_ptr, wret, img in write_cases:
                ref = run_call(ORIG_WRITE_BUF, img, r1=buf_ptr, write_ret=wret)
                got = run_call(cand["write_buf"], img, r1=buf_ptr, write_ret=wret)
                require(ref["r0"] == 35 and got["r0"] == 35, f"{label} WriteStatesToBuffer return != 35")
                require(ref == got, f"{label} WriteStatesToBuffer mismatch buf={buf_ptr:#x} wret={wret:#x}")

            neg = []
            if label == "O2":
                for m_idx, (nc_name, (old, new)) in enumerate(mutants):
                    mc = compile_chain(
                        tmpdir / f"{nc_name}.elf",
                        opt,
                        C_TEXT_BASES[label] + 0x20000 + m_idx * 0x10000,
                        defs,
                        mutant=(old, new),
                    )
                    rsf.map_c(vm, orig_pages, mc)
                    if nc_name == "NC1_save_overflow_off_by_one":
                        img = make_rsm_image(31, 0x40404040, seed=4)
                        detected = obs_void(run_call(ORIG_SAVE, img)) != obs_void(run_call(mc["save"], img))
                    elif nc_name == "NC2_restore_return_on_underflow":
                        img = make_rsm_image(0, 0x44444444, seed=13)
                        detected = obs_void(run_call(ORIG_RESTORE, img)) != obs_void(run_call(mc["restore"], img))
                    elif nc_name == "NC3_restore_skip_last_rs":
                        img = make_rsm_image(1, 0x11111111, seed=10)
                        detected = obs_void(run_call(ORIG_RESTORE, img)) != obs_void(run_call(mc["restore"], img))
                    else:  # NC4_write_buf_start_at_zero
                        img = make_rsm_image(0, 0xAAAAAAAA, seed=20)
                        detected = (
                            run_call(ORIG_WRITE_BUF, img, r1=0x00809000, write_ret=0)
                            != run_call(mc["write_buf"], img, r1=0x00809000, write_ret=0)
                        )
                    neg.append({"id": nc_name, "detected": detected})
            require(all(n["detected"] for n in neg), f"negative control escaped: {neg}")
            results.append({
                "configuration": label,
                "save_cases": len(save_cases),
                "restore_cases": len(restore_cases),
                "roundtrip_cases": 1,
                "write_buf_cases": len(write_cases),
                "mismatches": 0,
                "negative_controls": neg,
                "candidate_sha256": cand["sha256"],
            })

    receipt = {
        "schema": "rsm-save-restore-parent-diff/v1",
        "original": {
            "sha256": oracle.PINNED_SHA256,
            "entries": ["0x167fcc", "0x168050", "0x1682cc"],
        },
        "candidate": {
            "sources": SOURCES,
            "source_sha256": {n: sha256((BASE / n).read_bytes()) for n in SOURCES},
            "zero_stub_rsm_chain": True,
        },
        "equivalence_axis_4": "not_measured",
        "configs": results,
        "PASS": True,
    }
    rp = BASE / "rsm-save-restore-receipt.json"
    rp.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({
        "PASS": True,
        "configs": [r["configuration"] for r in results],
        "save_cases": len(save_cases),
        "restore_cases": len(restore_cases),
        "roundtrip_cases": 1,
        "write_buf_cases": len(write_cases),
        "negative_controls_detected": len(results[1]["negative_controls"]),
        "receipt_sha256": sha256(rp.read_bytes()),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
