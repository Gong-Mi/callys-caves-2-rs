#!/data/data/com.termux/files/usr/bin/python3
"""Parent differential gate: ARMv7 current_settings.c machine code vs pinned original.

Reuses the independent original-instruction observer (current_settings_oracle.py)
without modifying it. Loads both the pinned original ELF and the freshly compiled
C ELF into one Unicorn VM, seeds identical global inputs, and compares every GL
event (which_fn, target, pname, float bits, callback stage mutation) plus final
stage and stack balance. Includes machine-code/data negative controls.
"""
from __future__ import annotations

import argparse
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

import unicorn as ucmod
from elftools.elf.elffile import ELFFile
from unicorn import arm_const as arm

import current_settings_oracle as oracle

BASE = Path(__file__).resolve().parent
PYTHON = "/data/data/com.termux/files/usr/bin/python3"
C_TEXT_BASES = {"O0": 0x03000000, "O2": 0x03200000, "O2-no-inline": 0x03400000}
LINKER_TEMPLATE = """SECTIONS {{
  . = {text_base:#x};
  .text : {{ *(.text*) }}
  . = {data_base:#x};
  .rodata : {{ *(.rodata*) }}
  .data : {{ *(.data*) }}
  .bss : {{ *(.bss*) *(COMMON) }}
}}
"""
START_ASM = ".global _start\n.type _start,#function\n_start:\n  push {lr}\n  bl settings\n  pop {lr}\n  bx lr\n"
GLOBALS_DEF_C = """#include "current_settings.h"
volatile uint32_t g_CurrActiveTexture;
TextureWords *volatile _pLastTexture[8];
uint32_t g_TextureFilterMag[8];
uint32_t g_TextureFilterMin[8];
uint32_t g_TextureFilterMip[8];
uint32_t g_TextureWrapModeU[8];
uint32_t g_TextureWrapModeV[8];
uint32_t g_TextureMaxAniso[8];
float g_TextureMinMip[8];
float g_TextureMaxMip[8];
float g_TextureMipBias[8];
uint8_t g_SupportAniso;
uint8_t g_SupportLODBiasExt;
uint8_t g_SupportLODBias;
uint8_t g_SupportMinMaxLOD;
int32_t g_MaxAniso;
float g_MaxLODBias;
GlTexParameterf FuncPtr_glTexParameterf;
GlTexEnvf FuncPtr_glTexEnvf;
"""


def require(cond: bool, label: str) -> None:
    if not cond:
        raise RuntimeError(label)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compile_candidate(out: Path, opt: list[str], text_base: int) -> dict:
    script = out.with_suffix(".ld")
    start_s = out.with_suffix(".s")
    defs_c = out.with_suffix(".defs.c")
    script.write_text(LINKER_TEMPLATE.format(text_base=text_base, data_base=text_base + 0x10000))
    start_s.write_text(START_ASM)
    defs_c.write_text(GLOBALS_DEF_C)
    cmd = [
        "clang", "--target=armv7a-linux-androideabi", "-mfloat-abi=softfp",
        "-mfpu=vfpv3", *opt, "-std=c11", "-Wall", "-Wextra", "-Werror",
        "-ffreestanding", "-fno-builtin", "-fno-stack-protector",
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-pic",
        "-fno-pie", "-nostdlib", "-static", "-Wl,--build-id=none",
        "-Wl,-e,_start", f"-Wl,-T,{script}", "-I", str(BASE),
        str(BASE / "current_settings.c"), str(defs_c), str(start_s), "-o", str(out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    require(res.returncode == 0, f"compile failed: {shlex.join(cmd)}\n{res.stdout}{res.stderr}")
    data = out.read_bytes()
    elf = ELFFile(io.BytesIO(data))
    require(elf.elfclass == 32 and elf["e_machine"] == "EM_ARM", "candidate must be ARM ELF32")
    symtab = elf.get_section_by_name(".symtab")
    require(symtab is not None, "candidate missing .symtab")
    symbols = {}
    for name in ("_start", "settings", *oracle.SYMBOL_PINS.keys()):
        found = symtab.get_symbol_by_name(name) or []
        require(len(found) == 1, f"candidate symbol count: {name}")
        symbols[name] = (int(found[0]["st_value"]), int(found[0]["st_size"]))
    # Locate min_filter_matrix in .rodata for the negative control.
    mat = symtab.get_symbol_by_name("min_filter_matrix") or []
    matrix_va = int(mat[0]["st_value"]) if mat else None
    return {"data": data, "elf": elf, "symbols": symbols, "matrix_va": matrix_va,
            "sha256": sha256(data), "command": shlex.join(cmd)}


def map_candidate(vm: ucmod.Uc, orig_pages: set[int], cand: dict) -> None:
    mapped = {r[0] for r in vm.mem_regions()}
    for seg in cand["elf"].iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        va, filesz, memsz = int(seg["p_vaddr"]), int(seg["p_filesz"]), int(seg["p_memsz"])
        first = va & ~(oracle.PAGE - 1)
        for page in range(first, va + memsz, oracle.PAGE):
            require(page not in orig_pages, f"candidate segment overlaps original image at {page:#x}")
        oracle.reserve(vm, mapped, va, memsz)
        vm.mem_write(va, seg.data())
        if memsz > filesz:
            vm.mem_write(va + filesz, bytes(memsz - filesz))


def sync_candidate_globals(vm: ucmod.Uc, cand: dict, freeze_stage: bool = False) -> None:
    for name, (orig_va, size) in oracle.SYMBOL_PINS.items():
        c_va, c_size = cand["symbols"][name]
        require(c_size == size, f"symbol size mismatch for {name}: {c_size} != {size}")
        payload = bytes(vm.mem_read(orig_va, size))
        vm.mem_write(c_va, payload)


def run_candidate(vm: ucmod.Uc, cand: dict, spec: dict, *,
                  freeze_stage: bool = False, miswire_env: bool = False) -> list[dict]:
    # Reset original image globals/stack/registers to this case's initial input
    # before mirroring them into the candidate (the previous original run may
    # have left mutated stage state behind).
    oracle.seed_case(vm, spec)
    sync_candidate_globals(vm, cand)
    c_syms = cand["symbols"]
    if miswire_env:
        c_va, _ = c_syms["FuncPtr_glTexEnvf"]
        vm.mem_write(c_va, struct.pack("<I", oracle.PARAM_HOOK))
    else:
        c_va, _ = c_syms["FuncPtr_glTexEnvf"]
        vm.mem_write(c_va, struct.pack("<I", oracle.ENV_HOOK))
    c_va, _ = c_syms["FuncPtr_glTexParameterf"]
    vm.mem_write(c_va, struct.pack("<I", oracle.PARAM_HOOK))

    for i in range(13):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{i}"), 0)
    vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
    vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
    vm.reg_write(arm.UC_ARM_REG_FPSCR, 0)
    vm.reg_write(arm.UC_ARM_REG_FPEXC, 0x40000000)
    for i in range(32):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_D{i}"), 0)

    events: list[dict] = []
    mutation_state = {"done": False}
    stage_c_va, _ = c_syms["g_CurrActiveTexture"]

    def observe(cpu: ucmod.Uc, pc: int, size: int, which_fn: str) -> None:
        seq = len(events) + 1
        stage_before = oracle.read_word(cpu, oracle.CURR_STAGE)
        lr = cpu.reg_read(arm.UC_ARM_REG_LR)
        event = {
            "seq": seq,
            "which_fn": which_fn,
            "r0_target": oracle.hx(cpu.reg_read(arm.UC_ARM_REG_R0)),
            "r1_pname": oracle.hx(cpu.reg_read(arm.UC_ARM_REG_R1)),
            "r2_float_bits": oracle.hx(cpu.reg_read(arm.UC_ARM_REG_R2)),
            "stage_after_callback": stage_before,
        }
        if spec["mutate_at"] == seq and not mutation_state["done"]:
            new_stage = spec["mutate_to"]
            cpu.mem_write(oracle.CURR_STAGE, struct.pack("<I", new_stage))
            if not freeze_stage:
                cpu.mem_write(stage_c_va, struct.pack("<I", new_stage))
            mutation_state["done"] = True
            event["stage_after_callback"] = new_stage
        events.append(event)
        cpu.reg_write(arm.UC_ARM_REG_PC, lr)

    h1 = vm.hook_add(ucmod.UC_HOOK_CODE, observe, begin=oracle.PARAM_HOOK, end=oracle.PARAM_HOOK,
                     user_data="glTexParameterf")
    h2 = vm.hook_add(ucmod.UC_HOOK_CODE, observe, begin=oracle.ENV_HOOK, end=oracle.ENV_HOOK,
                     user_data="glTexEnvf")
    try:
        vm.emu_start(cand["symbols"]["_start"][0], oracle.STOP, count=100000)
    except ucmod.UcError as exc:
        raise RuntimeError({
            "case": spec["case_id"], "error": str(exc),
            "pc": oracle.hx(vm.reg_read(arm.UC_ARM_REG_PC)),
            "sp": oracle.hx(vm.reg_read(arm.UC_ARM_REG_SP)),
            "lr": oracle.hx(vm.reg_read(arm.UC_ARM_REG_LR)),
            "start": oracle.hx(cand["symbols"]["_start"][0]),
            "settings": oracle.hx(cand["symbols"]["settings"][0]),
            "events": events,
        }) from exc
    finally:
        vm.hook_del(h1)
        vm.hook_del(h2)
    pc = vm.reg_read(arm.UC_ARM_REG_PC)
    sp = vm.reg_read(arm.UC_ARM_REG_SP)
    require(pc == oracle.STOP, f"candidate did not return to STOP ({pc:#x})")
    require(sp == oracle.STACK, f"candidate stack imbalance ({sp:#x})")
    if spec["mutate_at"] is not None:
        require(mutation_state["done"], f"candidate did not reach mutation site {spec['case_id']}: got {len(events)} events {events}")
    return events


def comparable(events: list[dict]) -> list[tuple]:
    return [(e["which_fn"], e["r0_target"], e["r1_pname"], e["r2_float_bits"],
             e["stage_after_callback"]) for e in events]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", default=str(BASE / "current-settings-receipt.json"))
    args = parser.parse_args()
    require(sys.executable == PYTHON, f"use {PYTHON}")

    raw = oracle.ORACLE.read_bytes()
    orig_elf = oracle.pin_elf(raw)
    vm, mapping = oracle.load_image(raw, orig_elf)
    orig_pages = {r[0] for r in vm.mem_regions()}

    specs = [*oracle.build_matrix_specs(), *oracle.build_aniso_specs(), *oracle.build_lod_bias_specs()]
    callback_base = oracle.callback_base_spec()
    specs.append(callback_base)
    base_res = oracle.run_case(vm, callback_base)
    for k in range(1, len(base_res["events"]) + 1):
        specs.append(oracle.make_spec(
            f"callback:mutate_at_{k}_to_6", "callback_stage_reload", stage=3,
            texture_state="flags_bit2_and_bit5", filters=(1, 1, 2), supports=(1, 1, 1, 1),
            texture_max_aniso=8, global_max_aniso=16, mip_bias_bits=oracle.f32_bits(0.5),
            max_lod_bias_bits=oracle.f32_bits(3.0), min_mip_bits=oracle.f32_bits(0.5),
            max_mip_bits=oracle.f32_bits(2.5), mutate_at=k, mutate_to=6))

    configs = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2-no-inline", ["-O2", "-fno-inline"])]
    config_results = []
    with tempfile.TemporaryDirectory(prefix="wl72_cs_parent_", dir=os.environ["TMPDIR"]) as tmp:
        tmpdir = Path(tmp)
        for label, opt in configs:
            # Distinct text base per config avoids stale Unicorn TB reuse when
            # overwriting an already-executed code page in the same VM.
            cand = compile_candidate(tmpdir / f"candidate_{label}.elf", opt, C_TEXT_BASES[label])
            # Reserve C pages without colliding with the original image.
            map_candidate(vm, orig_pages, cand)

            mismatches = []
            event_total = 0
            for spec in specs:
                orig = oracle.run_case(vm, spec)
                got = run_candidate(vm, cand, spec)
                event_total += len(orig["events"])
                if comparable(orig["events"]) != comparable(got):
                    mismatches.append({
                        "case_id": spec["case_id"],
                        "original": comparable(orig["events"]),
                        "candidate": comparable(got),
                    })
            require(not mismatches, f"{label}: {len(mismatches)} mismatches, first={mismatches[0] if mismatches else None}")

            neg_controls = []
            if label == "O2":
                # NC1: corrupt min_filter_matrix[0][0] (9984 -> 9985) in candidate .rodata.
                require(cand["matrix_va"] is not None, "matrix symbol missing for NC1")
                vm.mem_write(cand["matrix_va"], struct.pack("<i", 9985))
                nc1 = next(s for s in specs if s["case_id"] == "matrix:flags_bit2_and_bit5:f000:s0000")
                nc1_orig = oracle.run_case(vm, nc1)
                nc1_got = run_candidate(vm, cand, nc1)
                neg_controls.append({
                    "id": "NC1_matrix_constant_flip",
                    "detected": comparable(nc1_orig["events"]) != comparable(nc1_got),
                })
                # Restore original matrix word before NC2-NC4.
                vm.mem_write(cand["matrix_va"], struct.pack("<i", 9984))

                # NC2: callback mutates original stage only; candidate keeps cached stage.
                nc2 = next(s for s in specs if s["case_id"] == "callback:mutate_at_1_to_6")
                nc2_orig = oracle.run_case(vm, nc2)
                nc2_got = run_candidate(vm, cand, nc2, freeze_stage=True)
                neg_controls.append({
                    "id": "NC2_suppressed_stage_reload",
                    "detected": comparable(nc2_orig["events"]) != comparable(nc2_got),
                })

                # NC3: candidate sees LODBiasExt=0 while original sees 1.
                nc3 = next(s for s in specs if s["case_id"] == "matrix:flags_bit2_and_bit5:f000:s1000")
                nc3_orig = oracle.run_case(vm, nc3)
                # Candidate receives ext=0 view while original ran with ext=1.
                nc3_candidate_view = dict(nc3)
                nc3_candidate_view["support"] = dict(nc3["support"], lod_bias_ext=0)
                nc3_got = run_candidate(vm, cand, nc3_candidate_view)
                neg_controls.append({
                    "id": "NC3_lod_bias_ext_dispatch_suppressed",
                    "detected": comparable(nc3_orig["events"]) != comparable(nc3_got),
                })

                # NC4: FuncPtr_glTexEnvf miswired to glTexParameterf hook.
                nc4_orig = oracle.run_case(vm, nc3)
                nc4_got = run_candidate(vm, cand, nc3, miswire_env=True)
                neg_controls.append({
                    "id": "NC4_glTexEnvf_miswired_to_Parameterf",
                    "detected": comparable(nc4_orig["events"]) != comparable(nc4_got),
                })

            require(all(x["detected"] for x in neg_controls), f"negative control escaped in {label}")
            config_results.append({
                "configuration": label,
                "compile_flags": opt,
                "candidate_elf_sha256": cand["sha256"],
                "candidate_settings_va": hex(cand["symbols"]["settings"][0]),
                "candidate_settings_size": cand["symbols"]["settings"][1],
                "cases_compared": len(specs),
                "events_compared": event_total,
                "mismatches": len(mismatches),
                "negative_controls": neg_controls,
            })

    c_src = (BASE / "current_settings.c").read_bytes()
    c_hdr = (BASE / "current_settings.h").read_bytes()
    receipt = {
        "schema": "current-settings-parent-diff/v1",
        "original": {"path": str(oracle.ORACLE), "sha256": oracle.PINNED_SHA256,
                     "symbol": "_Z26_SetCurrentTextureSettingsv", "va": hex(oracle.FUNCTION),
                     "size": oracle.FUNCTION_SIZE},
        "candidate": {"source": "current_settings.c", "source_sha256": sha256(c_src),
                      "header": "current_settings.h", "header_sha256": sha256(c_hdr)},
        "equivalence_axis_4": "not_measured",
        "scope": "ARMv7 single-function instruction differential under Unicorn ARMv7 Cortex-A15 against pinned original; synthetic GL hooks; no live GL driver, no hardware execution, no cross-ABI claim.",
        "configs": config_results,
        "PASS": True,
    }
    receipt_path = Path(args.receipt)
    receipt_path.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({
        "PASS": True, "cases": len(specs),
        "events_per_config": config_results[0]["events_compared"],
        "configs": [c["configuration"] for c in config_results],
        "negative_controls_detected": sum(len(c["negative_controls"]) for c in config_results),
        "receipt": str(receipt_path),
        "receipt_sha256": sha256(receipt_path.read_bytes()),
    }, sort_keys=True))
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
