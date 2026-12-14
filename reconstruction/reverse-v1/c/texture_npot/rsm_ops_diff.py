#!/data/data/com.termux/files/usr/bin/python3
"""Parent differential gate for RenderStateManager ops (SetRenderState, GetRenderState,
GetSamplerState, Force) against pinned ARMv7 libyoyo.so.

Force is real-linked through the full zero-stub chain:
  rsm_force -> rsm_flush -> {graphics_render_state, set_sampler_state}
            -> update_current_settings -> _SetCurrentTextureSettings -> GL hooks.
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
C_TEXT_BASES = {"O0": 0x03600000, "O2": 0x03800000, "O2-noinline": 0x03A00000}
SOURCES = ["rsm_ops.c", "render_state_flush.c", "graphics_render_state.c",
           "set_sampler_state.c", "update_current_settings.c", "current_settings.c"]

ORIG_SET_RS = 0x167E64
ORIG_GET_RS = 0x167F8C
ORIG_GET_SS = 0x167FA0
ORIG_FORCE = 0x168294

START_ASM = """
.syntax unified
.arm
.global _start_set_rs
.global _start_get_rs
.global _start_get_ss
.global _start_force
.text
_start_set_rs:
    b rsm_set_render_state
_start_get_rs:
    b rsm_get_render_state
_start_get_ss:
    b rsm_get_sampler_state
_start_force:
    b rsm_force
"""


def require(cond: bool, label: str) -> None:
    if not cond:
        raise RuntimeError(label)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compile_chain(out: Path, opt: list[str], text_base: int, defs: dict[str, int],
                  mutant: tuple[str, str] | None = None) -> dict:
    script = out.with_suffix(".ld")
    start_s = out.with_suffix(".s")
    script.write_text(rsf.LINKER_TEMPLATE.format(text_base=text_base, data_base=text_base + 0x10000))
    start_s.write_text(START_ASM)
    src = BASE / "rsm_ops.c"
    sources = [str(BASE / s) for s in SOURCES]
    if mutant:
        text = src.read_text()
        require(text.count(mutant[0]) == 1, f"mutant anchor drift: {mutant[0]!r}")
        msrc = out.with_suffix(".mutant.c")
        msrc.write_text(text.replace(mutant[0], mutant[1]))
        sources[0] = str(msrc)
    def_flags = [f"-Wl,--defsym={n}={v:#x}" for n, v in defs.items()]
    def_flags += ["-Wl,--defsym=graphics_set_render_state=graphics_render_state",
                  "-Wl,--defsym=graphics_set_sampler_state=set_sampler_state"]
    cmd = [
        "clang", "--target=armv7a-linux-androideabi", "-mfloat-abi=softfp",
        "-mfpu=vfpv3", *opt, "-std=c11", "-Wall", "-Wextra", "-Werror",
        "-ffreestanding", "-fno-builtin", "-fno-strict-aliasing", "-fno-stack-protector",
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-pic",
        "-fno-pie", "-nostdlib", "-static", "-Wl,--build-id=none",
        "-Wl,-e,_start_force", f"-Wl,-T,{script}", *def_flags, "-I", str(BASE),
        *sources, str(start_s), "-o", str(out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    require(res.returncode == 0, f"compile failed: {shlex.join(cmd)}\n{res.stdout}{res.stderr}")
    data = out.read_bytes()
    elf = ELFFile(io.BytesIO(data))
    syms = {s.name: int(s["st_value"]) for s in elf.get_section_by_name(".symtab").iter_symbols()}
    return {
        "data": data, "elf": elf, "sha256": sha256(data),
        "set_rs": syms["_start_set_rs"],
        "get_rs": syms["_start_get_rs"],
        "get_ss": syms["_start_get_ss"],
        "force": syms["_start_force"],
    }


def main() -> int:
    require(sys.executable == PYTHON, f"use {PYTHON}")
    raw = oracle.ORACLE.read_bytes()
    elf, segments, function_ptrs, objects = gro.pin_elf(raw)
    vm, _, writable_baseline = gro.load_image(raw, elf, segments, function_ptrs)
    hook_map = {item["hook_va"]: item["gl_name"] for item in function_ptrs}
    mapped0 = {r[0] for r in vm.mem_regions()}
    gro.reserve(vm, mapped0, rsf.RSM_VA, rsf.RSM_SIZE)
    gro.reserve(vm, mapped0, ucs.inv.OBJ, 0x1000)
    gro.reserve(vm, mapped0, ucs.ACTIVE_HOOK, 0x1000)
    orig_pages = {r[0] for r in vm.mem_regions()}

    defs = dict(ucs.build_defs(), **inv.resolve(raw))
    for obj in objects:
        defs[obj["name"]] = obj["va"]
    for item in function_ptrs:
        defs[item["name"]] = item["va"]
    hook_slots = {item["va"] for item in function_ptrs}

    def reset_state(gl2: int = 0, rt_active: int = 0) -> None:
        for va, data in writable_baseline:
            vm.mem_write(va, data)
        for item in function_ptrs:
            vm.mem_write(item["va"], struct.pack("<I", item["hook_va"]))
        rsf.fill_rsm(vm, 3)
        for i in range(36):
            vm.mem_write(rsf.RSM_VA + 0x1E0 + 4 * i, struct.pack("<I", i % 4))
        for i in range(80):
            vm.mem_write(rsf.RSM_VA + 0x270 + 4 * i, struct.pack("<I", (i % 3)))
        vm.mem_write(rsf.RSM_VA, struct.pack("<Q", 0))
        vm.mem_write(rsf.RSM_VA + 8, struct.pack("<Q", 0))
        vm.mem_write(rsf.RSM_VA + 944, struct.pack("<Q", 0))
        for st in (0, 1):
            obj = ucs.inv.OBJ + st * 0x100
            gro.reserve(vm, mapped0, obj, 0x100)
            vm.mem_write(obj, bytes(0x38))
            vm.mem_write(obj + 16, struct.pack("<I", 0x24))
            vm.mem_write(obj + 20, struct.pack("<I", 91 + st))
            vm.mem_write(defs["_pLastTexture"] + 4 * st, struct.pack("<I", obj))
        vm.mem_write(defs["_pLastActualTexture"], struct.pack("<I", ucs.inv.OBJ))
        vm.mem_write(defs["g_UsingGL2"], struct.pack("<i", gl2))
        vm.mem_write(defs["g_RenderTargetActive"], struct.pack("<I", rt_active))
        vm.mem_write(defs["g_CurrActiveTexture"], struct.pack("<I", 0))
        vm.mem_write(defs["g_MaxAniso"], struct.pack("<i", 16))
        vm.mem_write(defs["g_MaxLODBias"], struct.pack("<f", 2.0))
        for name in ("g_SupportAniso", "g_SupportLODBiasExt", "g_SupportMinMaxLOD"):
            vm.mem_write(defs[name], b"\x01")
        vm.mem_write(defs["g_SupportLODBias"], b"\x00")
        vm.mem_write(ucs.ACTIVE_HOOK, struct.pack("<I", 0xE12FFF1E))

    def call_simple(entry: int, r1: int = 0, r2: int = 0) -> tuple[int, bytes]:
        for r in range(13):
            vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
        vm.reg_write(arm.UC_ARM_REG_R0, rsf.RSM_VA)
        vm.reg_write(arm.UC_ARM_REG_R1, r1 & 0xFFFFFFFF)
        vm.reg_write(arm.UC_ARM_REG_R2, r2 & 0xFFFFFFFF)
        vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
        vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
        vm.emu_start(entry, oracle.STOP, count=20000)
        require(vm.reg_read(arm.UC_ARM_REG_PC) == oracle.STOP, f"{entry:#x} did not return")
        return vm.reg_read(arm.UC_ARM_REG_R0), bytes(vm.mem_read(rsf.RSM_VA, rsf.RSM_SIZE))

    def run_force(entry: int, gl2: int, rt_active: int, pre_sampler_dirty: int) -> dict:
        reset_state(gl2, rt_active)
        vm.mem_write(rsf.RSM_VA + 8, struct.pack("<Q", pre_sampler_dirty))
        for r in range(13):
            vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
        vm.reg_write(arm.UC_ARM_REG_R0, rsf.RSM_VA)
        vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
        vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
        events: list[tuple] = []

        def obs_gl(cpu, pc, size, gl_name):
            nargs = gro.GL_ARITY.get(gl_name, 4)
            args = tuple(cpu.reg_read(getattr(arm, f"UC_ARM_REG_R{i}")) for i in range(min(nargs, 4)))
            events.append((gl_name, *args))
            cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))

        def obs_active(cpu, pc, size, ud):
            events.append(("glActiveTexture", cpu.reg_read(arm.UC_ARM_REG_R0)))
            cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))

        handles = [vm.hook_add(UC_HOOK_CODE, obs_gl, begin=va, end=va, user_data=name)
                   for va, name in hook_map.items()]
        handles.append(vm.hook_add(UC_HOOK_CODE, obs_active,
                                   begin=ucs.ACTIVE_HOOK, end=ucs.ACTIVE_HOOK))
        try:
            vm.emu_start(entry, oracle.STOP, count=400000)
        finally:
            for h in handles:
                vm.hook_del(h)
        require(vm.reg_read(arm.UC_ARM_REG_PC) == oracle.STOP, f"force {entry:#x} did not return")
        return {
            "events": events,
            "rsm": bytes(vm.mem_read(rsf.RSM_VA, rsf.RSM_SIZE)),
        }

    # Test vectors
    set_rs_cases = []
    for state in (0, 1, 10, 31, 32, 35, 36, 63, 64, 80, 100):
        set_rs_cases.append((state, state % 4, 0, 0, 0))          # same as current (early return)
        set_rs_cases.append((state, 0x12345678, 0, 0, 0))         # dirty set
        set_rs_cases.append((state, 0x51003004 + state, 0xFFFF, 0xAA, 0x999))  # matches committed
    set_rs_cases.append((5, 0x77, 0x100, 0x0, 0x9999))            # total_dirty overwrite check

    get_rs_cases = [0, 1, 15, 34, 35, 36, 37, 0xFFFFFFFF]
    get_ss_cases = [(st, ss) for st in (0, 1, 7, 8, 0xFFFFFFFF) for ss in (0, 1, 9, 10, 0xFFFFFFFF)]
    force_cases = [
        (0, 0, 0),
        (1, 0, 0),
        (0, 1, 1 << 10),   # stage 1 already dirty is preserved (OR)
        (0, 2, 1 << 15),
    ]

    mutants = [
        ("NC1_skip_total_dirty_overwrite",
         ("    self->total_dirty = self->render_state_dirty | self->sampler_dirty;",
          "    self->total_dirty |= self->render_state_dirty | self->sampler_dirty;")),
        ("NC2_get_rs_off_by_one",
         ("    if (state > 35U)\n        return 0U;",
          "    if (state >= 35U)\n        return 0U;")),
        ("NC3_get_ss_reject_stage_7",
         ("    if (stage > 7U || state > 9U)",
          "    if (stage >= 7U || state > 9U)")),
        ("NC4_force_sampler_mask_all",
         ("    self->sampler_dirty |= UINT64_C(0x3ff);",
          "    self->sampler_dirty |= UINT64_C(0xfffff);")),
    ]

    configs = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2-noinline", ["-O2", "-fno-inline"])]
    results = []
    with tempfile.TemporaryDirectory(prefix="rsm_ops_diff_", dir=os.environ["TMPDIR"]) as td:
        tmpdir = Path(td)
        for label, opt in configs:
            cand = compile_chain(tmpdir / f"rsm_ops_{label}.elf", opt, C_TEXT_BASES[label], defs)
            rsf.map_c(vm, orig_pages, cand)

            # SetRenderState
            for state, val, rdirty, sdirty, tdirty in set_rs_cases:
                reset_state()
                vm.mem_write(rsf.RSM_VA, struct.pack("<Q", rdirty))
                vm.mem_write(rsf.RSM_VA + 8, struct.pack("<Q", sdirty))
                vm.mem_write(rsf.RSM_VA + 944, struct.pack("<Q", tdirty))
                saved = bytes(vm.mem_read(rsf.RSM_VA, rsf.RSM_SIZE))
                _, ref_mem = call_simple(ORIG_SET_RS, state, val)
                vm.mem_write(rsf.RSM_VA, saved)
                _, got_mem = call_simple(cand["set_rs"], state, val)
                require(ref_mem == got_mem, f"{label} SetRenderState mismatch state={state} val={val:#x}")

            # GetRenderState
            reset_state()
            for state in get_rs_cases:
                ref_r0, _ = call_simple(ORIG_GET_RS, state)
                got_r0, _ = call_simple(cand["get_rs"], state)
                require(ref_r0 == got_r0, f"{label} GetRenderState mismatch state={state:#x}")

            # GetSamplerState
            reset_state()
            for st, ss in get_ss_cases:
                ref_r0, _ = call_simple(ORIG_GET_SS, st, ss)
                got_r0, _ = call_simple(cand["get_ss"], st, ss)
                require(ref_r0 == got_r0, f"{label} GetSamplerState mismatch st={st} ss={ss}")

            # Force (full zero-stub 7-function chain)
            force_events = 0
            for gl2, rt, psd in force_cases:
                ref = run_force(ORIG_FORCE, gl2, rt, psd)
                got = run_force(cand["force"], gl2, rt, psd)
                force_events += len(ref["events"])
                require(ref == got, f"{label} Force mismatch gl2={gl2} rt={rt} psd={psd:#x}")

            neg = []
            if label == "O2":
                for m_idx, (nc_name, (old, new)) in enumerate(mutants):
                    mc = compile_chain(tmpdir / f"{nc_name}.elf", opt,
                                       C_TEXT_BASES[label] + 0x20000 + m_idx * 0x10000, defs,
                                       mutant=(old, new))
                    rsf.map_c(vm, orig_pages, mc)
                    if nc_name == "NC1_skip_total_dirty_overwrite":
                        reset_state()
                        vm.mem_write(rsf.RSM_VA + 944, struct.pack("<Q", 0x9999))
                        saved = bytes(vm.mem_read(rsf.RSM_VA, rsf.RSM_SIZE))
                        _, ref_m = call_simple(ORIG_SET_RS, 5, 0x77)
                        vm.mem_write(rsf.RSM_VA, saved)
                        _, got_m = call_simple(mc["set_rs"], 5, 0x77)
                        detected = ref_m != got_m
                    elif nc_name == "NC2_get_rs_off_by_one":
                        reset_state()
                        ref_r, _ = call_simple(ORIG_GET_RS, 35)
                        got_r, _ = call_simple(mc["get_rs"], 35)
                        detected = ref_r != got_r
                    elif nc_name == "NC3_get_ss_reject_stage_7":
                        reset_state()
                        vm.mem_write(rsf.RSM_VA + 0x270 + 4 * 70, struct.pack("<I", 0xCAFE))
                        ref_r, _ = call_simple(ORIG_GET_SS, 7, 0)
                        got_r, _ = call_simple(mc["get_ss"], 7, 0)
                        detected = ref_r != got_r
                    else:  # NC4_force_sampler_mask_all
                        detected = run_force(ORIG_FORCE, 0, 0, 0) != run_force(mc["force"], 0, 0, 0)
                    neg.append({"id": nc_name, "detected": detected})
            require(all(n["detected"] for n in neg), f"negative control escaped: {neg}")
            results.append({
                "configuration": label,
                "set_rs_cases": len(set_rs_cases),
                "get_rs_cases": len(get_rs_cases),
                "get_ss_cases": len(get_ss_cases),
                "force_cases": len(force_cases),
                "force_events": force_events,
                "mismatches": 0,
                "negative_controls": neg,
                "candidate_sha256": cand["sha256"],
            })

    receipt = {
        "schema": "rsm-ops-parent-diff/v1",
        "original": {"sha256": oracle.PINNED_SHA256,
                     "entries": ["0x167e64", "0x167f8c", "0x167fa0", "0x168294"]},
        "candidate": {"sources": SOURCES,
                      "source_sha256": {n: sha256((BASE / n).read_bytes()) for n in SOURCES},
                      "zero_stub_chain": True},
        "equivalence_axis_4": "not_measured",
        "configs": results,
        "PASS": True,
    }
    rp = BASE / "rsm-ops-receipt.json"
    rp.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({
        "PASS": True,
        "configs": [r["configuration"] for r in results],
        "set_rs_cases": len(set_rs_cases),
        "get_rs_cases": len(get_rs_cases),
        "get_ss_cases": len(get_ss_cases),
        "force_cases": len(force_cases),
        "force_events_per_config": results[0]["force_events"],
        "negative_controls_detected": len(results[1]["negative_controls"]),
        "receipt_sha256": sha256(rp.read_bytes()),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
