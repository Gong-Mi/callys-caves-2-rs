#!/data/data/com.termux/files/usr/bin/python3
"""Parent differential gate: UpdateCurrentTextureSettings + _SetCurrentTextureSettings.

Both functions are linked from C (update_current_settings.c + current_settings.c,
no settings stub) and compared against the original machine code executing both
functions (0x180ed4 -> 0x180b28) in one Unicorn VM over the shared original image.
Includes callback stage/backend mutations and four source-mutant negative controls.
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

import unicorn as ucmod
from elftools.elf.elffile import ELFFile
from unicorn import arm_const as arm

import current_settings_oracle as oracle
import invalidate_texture_check as inv

PYTHON = "/data/data/com.termux/files/usr/bin/python3"
BASE = Path(__file__).resolve().parent
ORIG_UPDATE = 0x180ED4
ACTIVE_HOOK = 0x00801000
C_TEXT_BASES = {"O0": 0x03000000, "O2": 0x03200000, "O2-noinline": 0x03400000}
LINKER_TEMPLATE = """SECTIONS {{
  . = {text_base:#x};
  .text : {{ *(.text*) }}
  . = {data_base:#x};
  .rodata : {{ *(.rodata*) }}
  .data : {{ *(.data*) }}
  .bss : {{ *(.bss*) *(COMMON) }}
}}
"""
START_ASM = ".global _start\n.type _start,#function\n_start:\n  push {lr}\n  bl update_settings\n  pop {lr}\n  bx lr\n"


def require(cond: bool, label: str) -> None:
    if not cond:
        raise RuntimeError(label)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_defs() -> dict[str, int]:
    base = inv.resolve(oracle.ORACLE.read_bytes())
    defs = {
        "g_UsingGL2": base["g_UsingGL2"],
        "g_CurrActiveTexture": oracle.CURR_STAGE,
        "g_pBlankTexture": base["g_pBlankTexture"],
        "_pLastActualTexture": base["_pLastActualTexture"],
        "_pLastTexture": oracle.LAST_TEXTURES,
        "FuncPtr_glActiveTexture": 0x479AC0,
        "FuncPtr_glTexParameterf": oracle.PARAMETER_PTR,
        "FuncPtr_glTexEnvf": oracle.ENV_PTR,
        "g_TextureFilterMag": oracle.FILTER_MAG,
        "g_TextureFilterMin": oracle.FILTER_MIN,
        "g_TextureFilterMip": oracle.FILTER_MIP,
        "g_TextureWrapModeU": oracle.WRAP_U,
        "g_TextureWrapModeV": oracle.WRAP_V,
        "g_TextureMaxAniso": oracle.MAX_ANISO_TABLE,
        "g_TextureMinMip": oracle.MIN_MIP,
        "g_TextureMaxMip": oracle.MAX_MIP,
        "g_TextureMipBias": oracle.MIP_BIAS,
        "g_SupportAniso": oracle.SUPPORT_ANISO,
        "g_SupportLODBiasExt": oracle.SUPPORT_LOD_BIAS_EXT,
        "g_SupportLODBias": oracle.SUPPORT_LOD_BIAS,
        "g_SupportMinMaxLOD": oracle.SUPPORT_MIN_MAX_LOD,
        "g_MaxAniso": oracle.MAX_ANISO,
        "g_MaxLODBias": oracle.MAX_LOD_BIAS,
    }
    return defs


def compile_pair(out: Path, opt: list[str], text_base: int, mutant: tuple[str, str] | None = None) -> dict:
    script = out.with_suffix(".ld")
    start_s = out.with_suffix(".s")
    script.write_text(LINKER_TEMPLATE.format(text_base=text_base, data_base=text_base + 0x10000))
    start_s.write_text(START_ASM)
    src_update = BASE / "update_current_settings.c"
    if mutant:
        text = src_update.read_text()
        require(text.count(mutant[0]) == 1, f"mutant anchor drift: {mutant[0]}")
        src_update = out.with_suffix(".mutant.c")
        src_update.write_text(text.replace(mutant[0], mutant[1]))
    defs = build_defs()
    cmd = [
        "clang", "--target=armv7a-linux-androideabi", "-mfloat-abi=softfp",
        "-mfpu=vfpv3", *opt, "-std=c11", "-Wall", "-Wextra", "-Werror",
        "-ffreestanding", "-fno-builtin", "-fno-stack-protector",
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-pic",
        "-fno-pie", "-nostdlib", "-static", "-Wl,--build-id=none",
        "-Wl,-e,_start", f"-Wl,-T,{script}",
        *[f"-Wl,--defsym={n}={v:#x}" for n, v in defs.items()],
        "-I", str(BASE), str(src_update), str(BASE / "current_settings.c"),
        str(start_s), "-o", str(out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    require(res.returncode == 0, f"compile failed: {shlex.join(cmd)}\n{res.stdout}{res.stderr}")
    data = out.read_bytes()
    elf = ELFFile(io.BytesIO(data))
    symtab = elf.get_section_by_name(".symtab")
    entry = next(int(s["st_value"]) for s in symtab.iter_symbols() if s.name == "_start")
    upd = next((hex(int(s["st_value"])), int(s["st_size"])) for s in symtab.iter_symbols() if s.name == "update_settings")
    return {"data": data, "elf": elf, "entry": entry, "update": upd, "sha256": sha256(data),
            "command": shlex.join(cmd)}


def map_candidate(vm: ucmod.Uc, orig_pages: set[int], cand: dict) -> None:
    mapped = {r[0] for r in vm.mem_regions()}
    for seg in cand["elf"].iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        va, memsz = int(seg["p_vaddr"]), int(seg["p_memsz"])
        first = va & ~(oracle.PAGE - 1)
        for page in range(first, va + memsz, oracle.PAGE):
            require(page not in orig_pages, f"candidate overlaps original at {page:#x}")
        oracle.reserve(vm, mapped, va, memsz)
        vm.mem_write(va, seg.data())
        if memsz > int(seg["p_filesz"]):
            vm.mem_write(va + int(seg["p_filesz"]), bytes(memsz - int(seg["p_filesz"])))


def seed(vm: ucmod.Uc, defs: dict[str, int], *, gl2: int, stage: int, curr: int,
         slot0: bool, actual: bool, slot_stage: bool, mutate_active_to: int | None = None,
         mutate_gl2_at_param: tuple[int, int] | None = None,
         r1: int = 0, r2: int = 0) -> None:
    objs = {1: inv.OBJ, 2: inv.OTHER}
    vm.mem_write(defs["g_UsingGL2"], struct.pack("<i", gl2))
    vm.mem_write(defs["g_CurrActiveTexture"], struct.pack("<I", curr))
    vm.mem_write(defs["_pLastActualTexture"], struct.pack("<I", inv.OBJ if actual else 0))
    for i in range(9):
        ptr = inv.OBJ if (i == 0 and slot0) or (i == stage and slot_stage) else 0
        vm.mem_write(defs["_pLastTexture"] + 4 * i, struct.pack("<I", ptr))
    for obj in objs.values():
        vm.mem_write(obj, bytes(0x38))
        vm.mem_write(obj + 16, struct.pack("<I", 0x24))
        vm.mem_write(obj + 24, struct.pack("<I", 0xFFFFFFFF))
    for i in range(8):
        vm.mem_write(oracle.FILTER_MAG + 4 * i, struct.pack("<I", i % 2))
        vm.mem_write(oracle.FILTER_MIN + 4 * i, struct.pack("<I", (i + 1) % 3))
        vm.mem_write(oracle.FILTER_MIP + 4 * i, struct.pack("<I", (i + 2) % 3))
        vm.mem_write(oracle.WRAP_U + 4 * i, struct.pack("<I", i % 2))
        vm.mem_write(oracle.WRAP_V + 4 * i, struct.pack("<I", (i + 1) % 2))
        vm.mem_write(oracle.MAX_ANISO_TABLE + 4 * i, struct.pack("<I", 4 + i))
        vm.mem_write(oracle.MIP_BIAS + 4 * i, struct.pack("<f", 0.25 * (i + 1)))
        vm.mem_write(oracle.MIN_MIP + 4 * i, struct.pack("<f", 0.5 + i))
        vm.mem_write(oracle.MAX_MIP + 4 * i, struct.pack("<f", 2.0 + i))
    vm.mem_write(defs["g_MaxAniso"], struct.pack("<i", 16))
    vm.mem_write(defs["g_MaxLODBias"], struct.pack("<f", 3.0))
    vm.mem_write(defs["g_SupportAniso"], b"\x01")
    vm.mem_write(defs["g_SupportLODBiasExt"], b"\x01")
    vm.mem_write(defs["g_SupportLODBias"], b"\x00")
    vm.mem_write(defs["g_SupportMinMaxLOD"], b"\x01")
    vm.mem_write(defs["FuncPtr_glActiveTexture"], struct.pack("<I", ACTIVE_HOOK))
    vm.mem_write(oracle.PARAMETER_PTR, struct.pack("<I", oracle.PARAM_HOOK))
    vm.mem_write(oracle.ENV_PTR, struct.pack("<I", oracle.ENV_HOOK))
    for r in range(13):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
    vm.reg_write(arm.UC_ARM_REG_R0, stage & 0xFFFFFFFF)
    vm.reg_write(arm.UC_ARM_REG_R1, r1 & 0xFFFFFFFF)
    vm.reg_write(arm.UC_ARM_REG_R2, r2 & 0xFFFFFFFF)
    vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
    vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)


def run(vm: ucmod.Uc, defs: dict[str, int], entry: int, extra_slot: tuple[int, bool] | None = None, **kw) -> dict:
    mutate_active_to = kw.get("mutate_active_to")
    mutate_gl2 = kw.get("mutate_gl2_at_param")
    seed(vm, defs, **kw)
    if extra_slot is not None:
        vm.mem_write(defs["_pLastTexture"] + 4 * extra_slot[0],
                     struct.pack("<I", inv.OBJ if extra_slot[1] else 0))
    events: list[tuple] = []
    param_count = {"n": 0}

    def active_obs(cpu: ucmod.Uc, pc: int, size: int, ud: str) -> None:
        arg0 = cpu.reg_read(arm.UC_ARM_REG_R0)
        events.append(("glActiveTexture", f"{arg0:#x}", oracle.read_word(cpu, oracle.CURR_STAGE)))
        if mutate_active_to is not None:
            cpu.mem_write(oracle.CURR_STAGE, struct.pack("<I", mutate_active_to))
        cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))

    def param_obs(cpu: ucmod.Uc, pc: int, size: int, which: str) -> None:
        t, p, v = (cpu.reg_read(getattr(arm, f"UC_ARM_REG_R{i}")) for i in range(3))
        param_count["n"] += 1
        events.append((which, f"{t:#x}", f"{p:#x}", f"{v:#010x}", oracle.read_word(cpu, oracle.CURR_STAGE)))
        if mutate_gl2 is not None and param_count["n"] == mutate_gl2[0]:
            cpu.mem_write(defs["g_UsingGL2"], struct.pack("<i", mutate_gl2[1]))
        cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))

    hs = [vm.hook_add(ucmod.UC_HOOK_CODE, active_obs, begin=ACTIVE_HOOK, end=ACTIVE_HOOK),
          vm.hook_add(ucmod.UC_HOOK_CODE, param_obs, begin=oracle.PARAM_HOOK, end=oracle.PARAM_HOOK, user_data="glTexParameterf"),
          vm.hook_add(ucmod.UC_HOOK_CODE, param_obs, begin=oracle.ENV_HOOK, end=oracle.ENV_HOOK, user_data="glTexEnvf")]
    try:
        vm.emu_start(entry, oracle.STOP, count=50000)
    except ucmod.UcError as exc:
        raise RuntimeError({"entry": hex(entry), "error": str(exc),
                            "pc": hex(vm.reg_read(arm.UC_ARM_REG_PC)),
                            "lr": hex(vm.reg_read(arm.UC_ARM_REG_LR)),
                            "sp": hex(vm.reg_read(arm.UC_ARM_REG_SP)),
                            "events": events}) from exc
    finally:
        for h in hs:
            vm.hook_del(h)
    require(vm.reg_read(arm.UC_ARM_REG_PC) == oracle.STOP, f"did not return to STOP ({vm.reg_read(arm.UC_ARM_REG_PC):#x})")
    require(vm.reg_read(arm.UC_ARM_REG_SP) == oracle.STACK, "stack imbalance")
    final = (oracle.read_word(vm, defs["g_UsingGL2"]), oracle.read_word(vm, oracle.CURR_STAGE))
    return {"events": events, "final": final}


def main() -> int:
    require(sys.executable == PYTHON, f"use {PYTHON}")
    raw = oracle.ORACLE.read_bytes()
    elf = oracle.pin_elf(raw)
    vm, _ = oracle.load_image(raw, elf)
    mapped0 = {r[0] for r in vm.mem_regions()}
    for addr in (inv.OBJ, inv.OTHER, ACTIVE_HOOK):
        oracle.reserve(vm, mapped0, addr, 0x1000)
    orig_pages = {r[0] for r in vm.mem_regions()}
    defs = build_defs()

    cases = []
    for gl2 in (0, 1, 2):
        for stage in (0, 1, 3, 7):
            for slot0 in (False, True):
                for actual in (False, True):
                    for slot_stage in (False, True):
                        for same in (False, True):
                            cases.append({"gl2": gl2, "stage": stage, "curr": stage if same else (stage + 1) % 8,
                                          "slot0": slot0, "actual": actual, "slot_stage": slot_stage})
    # Callback stage mutations from stage 3 -> k, covering _pLastTexture[k] null/non-null.
    for k in range(8):
        for slot_k in (False, True):
            cases.append({"gl2": 1, "stage": 3, "curr": 3, "slot0": True, "actual": True,
                          "slot_stage": slot_k, "mutate_active_to": k, "_slot_k": (k, slot_k)})
    # Backend mutations during first settings() GL callback.
    for new_gl2 in (0, 1, 2):
        cases.append({"gl2": 0, "stage": 2, "curr": 2, "slot0": True, "actual": True,
                      "slot_stage": True, "mutate_gl2_at_param": (1, new_gl2)})

    configs = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2-noinline", ["-O2", "-fno-inline"])]
    mutants = [
        ("NC1_no_stage_reload", ("requested_stage = g_CurrActiveTexture;", "(void)0;")),
        ("NC2_no_backend_reload", ("\n        using_gl2 = g_UsingGL2;", "\n        using_gl2 = 1;")),
        ("NC3_wrong_texture_unit_base", ("UINT32_C(0x84c0)", "UINT32_C(0x84c1)")),
        ("NC4_wrong_slot_checked", ("_pLastTexture[requested_stage] == NULL", "_pLastTexture[0] == NULL")),
    ]
    results = []
    with tempfile.TemporaryDirectory(prefix="wl72_ucs_parent_", dir=os.environ["TMPDIR"]) as td:
        tmpdir = Path(td)
        for label, opt in configs:
            cand = compile_pair(tmpdir / f"pair_{label}.elf", opt, C_TEXT_BASES[label])
            map_candidate(vm, orig_pages, cand)
            mismatches = []
            ev_total = 0
            for idx, kw in enumerate(cases):
                kw = dict(kw)
                slot_k = kw.pop("_slot_k", None)
                ref = run(vm, defs, ORIG_UPDATE, extra_slot=slot_k, **kw)
                got = run(vm, defs, cand["entry"], extra_slot=slot_k, **kw)
                ev_total += len(ref["events"])
                if ref != got:
                    mismatches.append({"case": idx, "kw": kw, "ref": ref, "got": got})
            require(not mismatches, f"{label}: {len(mismatches)} mismatches, first={mismatches[0] if mismatches else None}")

            neg = []
            if label == "O2":
                for m_idx, (nc_name, (old, new)) in enumerate(mutants):
                    mcand = compile_pair(tmpdir / f"{nc_name}.elf", opt,
                                         C_TEXT_BASES[label] + 0x20000 + m_idx * 0x10000,
                                         mutant=(old, new))
                    map_candidate(vm, orig_pages, mcand)
                    probe = {"gl2": 1, "stage": 3, "curr": 2, "slot0": True, "actual": True, "slot_stage": True}
                    if nc_name == "NC1_no_stage_reload":
                        probe["mutate_active_to"] = 4
                    elif nc_name == "NC2_no_backend_reload":
                        probe.update({"gl2": 0, "curr": 3, "mutate_gl2_at_param": (1, 2)})
                    elif nc_name == "NC4_wrong_slot_checked":
                        probe["slot0"] = False
                    ref = run(vm, defs, ORIG_UPDATE, **probe)
                    got = run(vm, defs, mcand["entry"], **probe)
                    neg.append({"id": nc_name, "detected": ref != got})
            require(all(n["detected"] for n in neg), f"negative control escaped: {neg}")
            results.append({"configuration": label, "cases": len(cases), "events_compared": ev_total,
                            "mismatches": 0, "candidate_sha256": cand["sha256"], "negative_controls": neg})

    receipt = {
        "schema": "update-current-settings-parent-diff/v1",
        "original": {"sha256": oracle.PINNED_SHA256, "symbol": "_Z28UpdateCurrentTextureSettingsi",
                     "va": hex(ORIG_UPDATE), "size": 196, "linked_callee": "_Z26_SetCurrentTextureSettingsv@0x180b28"},
        "candidate": {"sources": ["update_current_settings.c", "current_settings.c"],
                      "source_sha256": {n: sha256((BASE / n).read_bytes())
                                        for n in ("update_current_settings.c", "update_current_settings.h",
                                                  "current_settings.c", "current_settings.h")}},
        "equivalence_axis_4": "not_measured",
        "scope": "ARMv7 two-function real-linked chain differential under Unicorn against pinned original; synthetic GL hooks; no live GL driver or hardware execution.",
        "configs": results,
        "PASS": True,
    }
    rp = BASE / "update-current-settings-receipt.json"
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
