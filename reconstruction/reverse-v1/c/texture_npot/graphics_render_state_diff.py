#!/data/data/com.termux/files/usr/bin/python3
"""Parent capstone gate: six-function zero-stub chain from RenderStateManager::Flush to GL.

Candidate links render_state_flush.c + graphics_render_state.c + set_sampler_state.c
+ update_current_settings.c + current_settings.c with BOTH graphics_set_render_state
and graphics_set_sampler_state resolved to real recovered C bodies. Original executes
0x168134 -> 0x17fd24 / 0x1804b0 -> 0x180ed4 -> 0x180b28. All 128 FuncPtr_gl* slots are
redirected to the independent observer's hook page (graphics_render_state_oracle.py).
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
import invalidate_texture_check as inv
import render_state_flush_diff as rsf
import update_current_settings_diff as ucs

PYTHON = "/data/data/com.termux/files/usr/bin/python3"
BASE = Path(__file__).resolve().parent
ORIG_FLUSH = 0x168134
C_TEXT_BASES = {"O0": 0x03000000, "O2": 0x03200000, "O2-noinline": 0x03400000}
SOURCES = ["render_state_flush.c", "graphics_render_state.c", "set_sampler_state.c",
           "update_current_settings.c", "current_settings.c"]
WATCH_GLOBALS = ["g_UsingGL2", "g_RenderTargetActive", "g_ZEnable", "g_AlphaTestEnable",
                 "g_FogState", "g_LightingEnable", "g_ColourWriteEnable", "g_CullMode",
                 "g_AlphaRef", "g_SrcFIX", "g_DestFIX", "g_SrcBlend", "g_DestBlend",
                 "g_StencilPass", "g_StencilFail", "g_StencilZFail", "g_StencilRef",
                 "g_StencilFunc", "g_StencilMask", "g_FogStart", "g_FogEnd", "g_FogCol",
                 "g_CurrActiveTexture"]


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
    start_s.write_text(rsf.START_FLUSH_ASM)
    src = BASE / "graphics_render_state.c"
    sources = [str(BASE / s) for s in SOURCES]
    if mutant:
        text = src.read_text()
        require(text.count(mutant[0]) == 1, f"mutant anchor drift: {mutant[0]}")
        msrc = out.with_suffix(".mutant.c")
        msrc.write_text(text.replace(mutant[0], mutant[1]))
        sources[1] = str(msrc)
    def_flags = [f"-Wl,--defsym={n}={v:#x}" for n, v in defs.items()]
    def_flags += ["-Wl,--defsym=graphics_set_render_state=graphics_render_state",
                  "-Wl,--defsym=graphics_set_sampler_state=set_sampler_state"]
    cmd = [
        "clang", "--target=armv7a-linux-androideabi", "-mfloat-abi=softfp",
        "-mfpu=vfpv3", *opt, "-std=c11", "-Wall", "-Wextra", "-Werror",
        "-ffreestanding", "-fno-builtin", "-fno-strict-aliasing", "-fno-stack-protector",
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-pic",
        "-fno-pie", "-nostdlib", "-static", "-Wl,--build-id=none",
        "-Wl,-e,_start", f"-Wl,-T,{script}", *def_flags, "-I", str(BASE),
        *sources, str(start_s), "-o", str(out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    require(res.returncode == 0, f"compile failed: {shlex.join(cmd)}\n{res.stdout}{res.stderr}")
    data = out.read_bytes()
    elf = ELFFile(io.BytesIO(data))
    entry = next(int(s["st_value"]) for s in elf.get_section_by_name(".symtab").iter_symbols()
                 if s.name == "_start")
    return {"data": data, "elf": elf, "entry": entry, "sha256": sha256(data)}


def snapshot(vm, objects, hook_slots: set[int]) -> tuple:
    rsm = bytes(vm.mem_read(rsf.RSM_VA, rsf.RSM_SIZE))
    globals_state = tuple((o["name"], bytes(vm.mem_read(o["va"], o["size"])))
                          for o in objects if o["name"] in WATCH_GLOBALS and o["va"] not in hook_slots)
    tables = tuple(oracle.read_word(vm, va + 4 * i) for va in
                   (oracle.FILTER_MAG, oracle.FILTER_MIN, oracle.FILTER_MIP,
                    oracle.WRAP_U, oracle.WRAP_V, oracle.MAX_ANISO) for i in range(9))
    return rsm, globals_state, tables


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
    defs["g_RenderTargetActive"] = next(o["va"] for o in objects if o["name"] == "g_RenderTargetActive")
    hook_slots = {item["va"] for item in function_ptrs}

    def seed_all(gl2: int, rt_active: int, render_mask: int, sampler_mask: int, alpha_ref: int,
                 render_overrides: dict[int, int] | None = None) -> None:
        # Restore pristine writable image baseline before each arm so prior-run
        # global writes never leak into the next arm's initial state.
        for va, data in writable_baseline:
            vm.mem_write(va, data)
        # Re-apply all FuncPtr_gl* hooks before each arm.
        for item in function_ptrs:
            vm.mem_write(item["va"], struct.pack("<I", item["hook_va"]))
        rsf.fill_rsm(vm, 5)
        if render_overrides:
            for idx, val in render_overrides.items():
                vm.mem_write(rsf.RSM_VA + 0x1E0 + 4 * idx, struct.pack("<I", val & 0xFFFFFFFF))
        for i in range(80):
            vm.mem_write(rsf.RSM_VA + 0x270 + 4 * i, struct.pack("<I", i % 3))
        vm.mem_write(rsf.RSM_VA, struct.pack("<Q", render_mask))
        vm.mem_write(rsf.RSM_VA + 8, struct.pack("<Q", sampler_mask))
        # Texture stage 0..1 populated with mipmap flags.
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
        vm.mem_write(defs["g_AlphaRef"], struct.pack("<I", alpha_ref))
        for st in range(8):
            vm.mem_write(oracle.FILTER_MAG + 4 * st, struct.pack("<I", 1))
            vm.mem_write(oracle.FILTER_MIN + 4 * st, struct.pack("<I", 1))
            vm.mem_write(oracle.FILTER_MIP + 4 * st, struct.pack("<I", 2))
            vm.mem_write(oracle.WRAP_U + 4 * st, struct.pack("<I", 0))
            vm.mem_write(oracle.WRAP_V + 4 * st, struct.pack("<I", 0))
            vm.mem_write(oracle.MAX_ANISO_TABLE + 4 * st, struct.pack("<I", 8))
            vm.mem_write(oracle.MIP_BIAS + 4 * st, struct.pack("<f", 0.5))
            vm.mem_write(oracle.MIN_MIP + 4 * st, struct.pack("<f", 0.0))
            vm.mem_write(oracle.MAX_MIP + 4 * st, struct.pack("<f", 4.0))
        vm.mem_write(defs["g_MaxAniso"], struct.pack("<i", 16))
        vm.mem_write(defs["g_MaxLODBias"], struct.pack("<f", 2.0))
        for name in ("g_SupportAniso", "g_SupportLODBiasExt", "g_SupportMinMaxLOD"):
            vm.mem_write(defs[name], b"\x01")
        vm.mem_write(defs["g_SupportLODBias"], b"\x00")
        vm.mem_write(ucs.ACTIVE_HOOK, struct.pack("<I", 0xE12FFF1E))

    def run_arm(entry: int, is_orig: bool, gl2: int, rt_active: int,
                render_mask: int, sampler_mask: int, alpha_ref: int, r1: int = 0,
                render_overrides: dict[int, int] | None = None) -> dict:
        seed_all(gl2, rt_active, render_mask, sampler_mask, alpha_ref, render_overrides)
        for r in range(13):
            vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
        vm.reg_write(arm.UC_ARM_REG_R0, rsf.RSM_VA)
        vm.reg_write(arm.UC_ARM_REG_R1, r1)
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

        handles = [vm.hook_add(__import__("unicorn").UC_HOOK_CODE, obs_gl, begin=va, end=va, user_data=name)
                   for va, name in hook_map.items()]
        handles.append(vm.hook_add(__import__("unicorn").UC_HOOK_CODE, obs_active,
                                   begin=ucs.ACTIVE_HOOK, end=ucs.ACTIVE_HOOK))
        try:
            vm.emu_start(entry, oracle.STOP, count=400000)
        finally:
            for h in handles:
                vm.hook_del(h)
        require(vm.reg_read(arm.UC_ARM_REG_PC) == oracle.STOP,
                f"arm {entry:#x} did not return ({vm.reg_read(arm.UC_ARM_REG_PC):#x})")
        return {"events": events, "snap": snapshot(vm, objects, hook_slots)}

    # All 36 RSM render-state indices (0..35, covering SetRenderState states 1..32 and
    # the trailing no-op slots 33..35) + stage0/1 sampler slots.
    full_render_mask = (1 << 36) - 1
    sampler_mask = 0x3FFFF  # slots 0..17 (stages 0 and 1)

    # Build targeted state vectors so every lookup table entry, boolean polarity,
    # cull-mode/RT polarity, and signed AlphaRef path is executed against the original.
    def make_table_sweep(step: int) -> dict[int, int]:
        blend = 2 + (step % 10)        # 2..11 (all 10 blend table entries)
        cmp_op = 1 + (step % 7)        # 1..7  (all 7 comparison table entries)
        stencil_op = 2 + (step % 7)    # 2..8  (all 7 stencil op table entries)
        fog_mode = step % 3            # 0..2  (all 3 fog mode table entries)
        cull_mode = step % 4           # 0..3  (off / cw / ccw / off)
        return {
            1: step & 1,               # ZEnable
            3: step % 3,               # ShadeMode (1 = GL_FLAT)
            4: step & 1,               # ZWriteEnable
            5: step & 1,               # AlphaTestEnable
            6: blend,                  # SrcBlend
            7: 2 + ((step + 5) % 10),  # DestBlend
            8: cull_mode,              # CullMode
            9: cmp_op,                 # DepthFunc
            10: [0, 128, 255, 0xFFFFFF80][step % 4],  # AlphaRef (writes g_AlphaRef before 11)
            11: cmp_op,                # AlphaFunc
            12: step & 1,              # BlendEnable
            13: step & 1,              # FogEnable
            15: 0x00112233 if (step & 1) == 0 else 0x00FF8040,  # FogColor
            16: fog_mode,              # FogMode
            17: 0x3F800000,            # FogStart = 1.0f
            18: 0x42C80000,            # FogEnd   = 100.0f
            21: step & 1,              # LightingEnable
            24: (step * 5) & 0xF,      # ColourWriteEnable
            25: step & 1,              # StencilEnable
            26: stencil_op,            # StencilFail
            27: 2 + ((step + 2) % 7),  # StencilZFail
            28: 2 + ((step + 4) % 7),  # StencilPass
            29: cmp_op,                # StencilFunc
            30: step - 3,              # StencilRef (signed negative & positive)
            31: 0x0F if (step & 1) == 0 else 0xFFFFFFFF,  # StencilFuncMask
            32: 0xAA if (step & 1) == 0 else 0x55555555,  # StencilWriteMask
        }

    cases: list[tuple[int, int, int, dict[int, int] | None]] = (
        # Out-of-range defaults (fill_rsm garbage words 0x510050xx)
        [(gl2, rt, 0, None) for gl2 in (0, 1) for rt in (0, 1, 2)]
        # All-zero / disable sweep
        + [(gl2, rt, 0, {i: 0 for i in range(36)}) for gl2 in (0, 1) for rt in (0, 1, 2)]
        # Full table sweep (10 steps covers all 10 blend, 7 cmp, 7 stencil, 3 fog, 4 cull entries)
        + [(0, step % 3, 0, make_table_sweep(step)) for step in range(10)]
        # GL2 mode with non-zero AlphaRef/Cull/Fog
        + [(1, rt, 0, make_table_sweep(rt + 1)) for rt in (0, 1, 2)]
        # Out-of-range high/low boundary probes for each table
        + [(0, 0, 0, {6: 1, 7: 12, 9: 0, 10: 0xFFFFFF80, 11: 8, 16: 3, 26: 1, 27: 9, 28: 0, 29: 8})]
    )
    mutants = [
        ("NC1_comparison_table_off", ("        0x0200U, 0x0201U, 0x0202U,",
                                     "        0x0201U, 0x0202U, 0x0203U,")),
        ("NC2_alpha_ref_unsigned", ("(float)(int32_t)g_AlphaRef / 255.0f",
                                   "(float)(uint32_t)g_AlphaRef / 255.0f")),
        ("NC3_cull_face_polarity", ("return (g_RenderTargetActive == 1U) ? 0x0901U : 0x0900U;",
                                   "return (g_RenderTargetActive == 1U) ? 0x0900U : 0x0901U;")),
        ("NC4_no_zenable_writeback", ("        g_ZEnable = (uint8_t)(value != 0U);\n", "")),
    ]
    configs = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2-noinline", ["-O2", "-fno-inline"])]
    results = []
    with tempfile.TemporaryDirectory(prefix="wl72_grs_parent_", dir=os.environ["TMPDIR"]) as td:
        tmpdir = Path(td)
        for label, opt in configs:
            cand = compile_chain(tmpdir / f"capstone_{label}.elf", opt, C_TEXT_BASES[label], defs)
            rsf.map_c(vm, orig_pages, cand)
            ev_total = 0
            for gl2, rt, aref, ov in cases:
                ref = run_arm(ORIG_FLUSH, True, gl2, rt, full_render_mask, sampler_mask, aref,
                              render_overrides=ov)
                got = run_arm(cand["entry"], False, gl2, rt, full_render_mask, sampler_mask, aref,
                              render_overrides=ov)
                ev_total += len(ref["events"])
                if ref != got:
                    first_ev = next((i for i in range(min(len(ref["events"]), len(got["events"])))
                                     if ref["events"][i] != got["events"][i]), None)
                    raise RuntimeError({
                        "case": (gl2, rt, hex(aref), ov),
                        "ev_lens": (len(ref["events"]), len(got["events"])),
                        "first_ev_idx": first_ev,
                        "ref_ev": ref["events"][max(0, (first_ev or 1)-1):(first_ev or 1)+2],
                        "got_ev": got["events"][max(0, (first_ev or 1)-1):(first_ev or 1)+2],
                        "snap_eq": ref["snap"] == got["snap"],
                    })
            neg = []
            if label == "O2":
                for m_idx, (nc_name, (old, new)) in enumerate(mutants):
                    mc = compile_chain(tmpdir / f"{nc_name}.elf", opt,
                                       C_TEXT_BASES[label] + 0x20000 + m_idx * 0x10000, defs,
                                       mutant=(old, new))
                    rsf.map_c(vm, orig_pages, mc)
                    # Targeted 0-based RSM dirty bit probe per mutant so Flush enters the exact
                    # mutated SetRenderState(index, value) branch (index == state).
                    if nc_name == "NC1_comparison_table_off":
                        probe_mask = 1 << 9             # index 9 -> DepthFunc
                        overrides = {9: 2}
                    elif nc_name == "NC2_alpha_ref_unsigned":
                        probe_mask = (1 << 10) | (1 << 11)  # index 10 AlphaRef then 11 AlphaFunc
                        overrides = {10: 0xFFFFFF80, 11: 4}
                    elif nc_name == "NC3_cull_face_polarity":
                        probe_mask = 1 << 8             # index 8 -> CullMode
                        overrides = {8: 1}
                    else:
                        probe_mask = 1 << 1             # index 1 -> ZEnable
                        overrides = {1: 1}
                    ref = run_arm(ORIG_FLUSH, True, 0, 0, probe_mask, 0, 0,
                                  render_overrides=overrides)
                    got = run_arm(mc["entry"], False, 0, 0, probe_mask, 0, 0,
                                  render_overrides=overrides)
                    neg.append({"id": nc_name, "detected": ref != got})
            require(all(n["detected"] for n in neg), f"negative control escaped: {neg}")
            results.append({"configuration": label, "cases": len(cases), "events_compared": ev_total,
                            "mismatches": 0, "negative_controls": neg, "candidate_sha256": cand["sha256"]})

    receipt = {
        "schema": "graphics-render-state-capstone-diff/v1",
        "original": {"sha256": oracle.PINNED_SHA256, "entry": "_ZN18RenderStateManager5FlushEv@0x168134"},
        "candidate": {"sources": SOURCES,
                      "source_sha256": {n: sha256((BASE / n).read_bytes()) for n in SOURCES},
                      "zero_stub_chain": True,
                      "external_hooks_only": ["FuncPtr_gl* (128 slots)", "FuncPtr_glActiveTexture"]},
        "equivalence_axis_4": "not_measured",
        "configs": results,
        "PASS": True,
    }
    rp = BASE / "graphics-render-state-receipt.json"
    rp.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({"PASS": True, "zero_stub_six_function_chain": True,
                      "cases_per_config": len(cases), "events_per_config": results[0]["events_compared"],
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
