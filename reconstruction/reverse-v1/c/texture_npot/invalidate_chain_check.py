#!/data/data/com.termux/files/usr/bin/python3
"""Parent integration gate: _InvalidateTextureState C chain linked with real settings().

invalidate_texture.c + life.c + current_settings.c are compiled together with NO
stub/defsym for `settings`: invalidate()'s BL binds directly to current_settings.c.
All shared globals bind via --defsym to the pinned original VAs, so original and
candidate execute against the exact same memory image in one Unicorn VM.
"""
from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
from pathlib import Path

import unicorn as ucmod
from unicorn import arm_const as arm

import current_settings_oracle as oracle
import invalidate_texture_check as inv

PYTHON = "/data/data/com.termux/files/usr/bin/python3"
BASE = Path(__file__).resolve().parent
CREATE_VA = 0x182104
DEL_HOOKS = {name: 0x00800200 + i * 4 for i, name in enumerate(inv.DELETES)}
DIS_HOOK = 0x00800300
BIND_HOOK = 0x00800304


def comparable_events(events: list[dict]) -> list[tuple]:
    return [(e["label"], tuple(e["args"]), e["stage"]) for e in events]


def run_one(vm: ucmod.Uc, entry: int, case: tuple, defs: dict, orig_image: bool) -> list[dict]:
    gl, stage, blank_ptr, slot0, swaps, match_st = case
    # Reset mutable state in the shared original image.
    for name in inv.DELETES:
        vm.mem_write(defs[name], struct.pack("<I", DEL_HOOKS[name]))
    vm.mem_write(defs["g_UsingGL2"], struct.pack("<i", gl))
    vm.mem_write(defs["g_CurrActiveTexture"], struct.pack("<I", stage))
    vm.mem_write(defs["g_pBlankTexture"], struct.pack("<I", blank_ptr))
    for i in range(8):
        val = slot0 if i == (match_st if match_st else 0) else 0
        vm.mem_write(defs["_pLastTexture"] + 4 * i, struct.pack("<I", val))
    vm.mem_write(defs["g_numTextureSwaps"], struct.pack("<I", swaps))
    vm.mem_write(defs["_pLastActualTexture"], struct.pack("<I", inv.OBJ))
    vm.mem_write(defs["FuncPtr_glDisable"], struct.pack("<I", DIS_HOOK))
    vm.mem_write(defs["FuncPtr_glBindTexture"], struct.pack("<I", BIND_HOOK))
    vm.mem_write(oracle.PARAMETER_PTR, struct.pack("<I", oracle.PARAM_HOOK))
    vm.mem_write(oracle.ENV_PTR, struct.pack("<I", oracle.ENV_HOOK))
    # Seed texture objects: slot0 (if any) and blank object.
    for obj in (inv.OBJ, inv.OTHER):
        vm.mem_write(obj, bytes(0x38))
        vm.mem_write(obj + 20, struct.pack("<I", 77 if obj == inv.OBJ else 88))
        vm.mem_write(obj + 24, struct.pack("<I", 0xFFFFFFFF))
        vm.mem_write(obj + 28, struct.pack("<I", 0xFFFFFFFF))
        vm.mem_write(obj + 32, struct.pack("<I", 0xFFFFFFFF))
    vm.mem_write(inv.OBJ + 16, struct.pack("<I", 0x24))  # blank has mip + wrap override
    # Distinct per-stage filter tables so stage reloads are observable.
    for i in range(8):
        vm.mem_write(oracle.FILTER_MAG + 4 * i, struct.pack("<I", i % 2))
        vm.mem_write(oracle.FILTER_MIN + 4 * i, struct.pack("<I", (i + 1) % 3))
        vm.mem_write(oracle.FILTER_MIP + 4 * i, struct.pack("<I", (i + 2) % 3))
        vm.mem_write(oracle.WRAP_U + 4 * i, struct.pack("<I", 0))
        vm.mem_write(oracle.WRAP_V + 4 * i, struct.pack("<I", 0))

    for r in range(13):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
    vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
    vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)

    events: list[dict] = []
    create_hook = CREATE_VA if orig_image else None
    c_create = 0x00800400
    if not orig_image:
        vm.mem_write(c_create, struct.pack("<I", 0xE12FFF1E))

    def observe(cpu: ucmod.Uc, pc: int, size: int, label: str) -> None:
        nargs = {"disable": 1, "bind": 2, "glTexParameterf": 3, "glTexEnvf": 3,
                 "create": 3, "del_tex": 2}.get(label, 0)
        args = [cpu.reg_read(getattr(arm, f"UC_ARM_REG_R{i}")) for i in range(nargs)]
        if label in ("glTexParameterf", "glTexEnvf"):
            args[2] = f"{args[2]:#010x}"
        events.append({
            "label": label,
            "args": args,
            "stage": oracle.read_word(cpu, oracle.CURR_STAGE),
        })
        if label == "create":
            cpu.mem_write(inv.OBJ + 20, struct.pack("<I", 91))
        cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))

    targets = {
        DIS_HOOK: "disable",
        BIND_HOOK: "bind",
        oracle.PARAM_HOOK: "glTexParameterf",
        oracle.ENV_HOOK: "glTexEnvf",
        DEL_HOOKS["del_tex"]: "del_tex",
    }
    targets[create_hook if orig_image else c_create] = "create"
    handles = [vm.hook_add(ucmod.UC_HOOK_CODE, observe, begin=va, end=va, user_data=lbl)
               for va, lbl in targets.items()]
    try:
        vm.emu_start(entry, oracle.STOP, count=20000)
    finally:
        for h in handles:
            vm.hook_del(h)
    if vm.reg_read(arm.UC_ARM_REG_PC) != oracle.STOP:
        raise RuntimeError(f"entry {entry:#x} did not return to STOP (case={case})")
    return events


def main() -> int:
    if sys.executable != PYTHON:
        raise RuntimeError(f"use {PYTHON}")
    raw = oracle.ORACLE.read_bytes()
    elf = oracle.pin_elf(raw)
    vm, _ = oracle.load_image(raw, elf)
    mapped0 = {r[0] for r in vm.mem_regions()}
    for addr in (inv.OBJ, inv.OTHER, 0x00800000):
        oracle.reserve(vm, mapped0, addr, 0x1000)
    orig_pages = {r[0] for r in vm.mem_regions()}
    base = inv.resolve(raw)
    # Bind all globals to original VAs, deliberately OMITTING `settings` so the
    # linker resolves invalidate()'s call to current_settings.c's real body.
    defs = dict(base, create=CREATE_VA, gl2=base["g_UsingGL2"],
                g_TextureFilterMag=oracle.FILTER_MAG, g_TextureFilterMin=oracle.FILTER_MIN,
                g_TextureFilterMip=oracle.FILTER_MIP, g_TextureWrapModeU=oracle.WRAP_U,
                g_TextureWrapModeV=oracle.WRAP_V, g_TextureMaxAniso=oracle.MAX_ANISO_TABLE,
                g_TextureMinMip=oracle.MIN_MIP, g_TextureMaxMip=oracle.MAX_MIP,
                g_TextureMipBias=oracle.MIP_BIAS, g_SupportAniso=oracle.SUPPORT_ANISO,
                g_SupportLODBiasExt=oracle.SUPPORT_LOD_BIAS_EXT,
                g_SupportLODBias=oracle.SUPPORT_LOD_BIAS,
                g_SupportMinMaxLOD=oracle.SUPPORT_MIN_MAX_LOD,
                g_MaxAniso=oracle.MAX_ANISO, g_MaxLODBias=oracle.MAX_LOD_BIAS,
                FuncPtr_glTexParameterf=oracle.PARAMETER_PTR, FuncPtr_glTexEnvf=oracle.ENV_PTR)
    defs.update(DEL_HOOKS)

    import io
    import subprocess
    from elftools.elf.elffile import ELFFile
    configs = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2-noinline", ["-O2", "-fno-inline-functions"])]
    cases = [(gl, st, blank, slot0, sw, 0)
             for gl in (0, 1, 2) for st in (0, 3, 7)
             for blank in (0, inv.OBJ) for slot0 in (0, inv.OTHER, inv.OBJ) for sw in (0, 5)]
    expanded = []
    for c in cases:
        expanded.append(c)
        if c[1] != 0:
            expanded.append((c[0], c[1], c[2], c[3], c[4], c[1]))
    results = []
    with tempfile.TemporaryDirectory(prefix="wl72_chain_", dir=os.environ["TMPDIR"]) as td:
        for label, opt in configs:
            exe = Path(td) / f"chain_{label}.elf"
            cmd = ["clang", "--target=armv7a-none-eabi", "-mcpu=cortex-a15", "-marm",
                   "-mfloat-abi=softfp", *opt, "-std=c11", "-Wall", "-Wextra", "-Werror",
                   "-ffreestanding", "-fno-vectorize", "-fno-slp-vectorize", "-fno-builtin",
                   "-fno-stack-protector", "-nostdlib", "-I", str(BASE),
                   "-Wl,-Ttext=0x900000", "-Wl,-e,invalidate", "-Wl,--build-id=none",
                   *[f"-Wl,--defsym={n}={v:#x}" for n, v in defs.items()],
                   str(BASE / "invalidate_texture.c"), str(BASE / "life.c"),
                   str(BASE / "current_settings.c"), "-o", str(exe)]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0:
                print("COMPILE FAIL:", res.stderr, file=sys.stderr)
                return 1
            data = exe.read_bytes()
            c_elf = ELFFile(io.BytesIO(data))
            mapped = {r[0] for r in vm.mem_regions()}
            for seg in c_elf.iter_segments():
                if seg["p_type"] == "PT_LOAD":
                    oracle.reserve(vm, mapped, int(seg["p_vaddr"]), int(seg["p_memsz"]))
                    vm.mem_write(int(seg["p_vaddr"]), seg.data())
            entry = next(int(s["st_value"]) for s in c_elf.get_section_by_name(".symtab").iter_symbols()
                         if s.name == "invalidate")
            mismatches = []
            ev_total = 0
            for case in expanded:
                gl, st, blank, slot0, sw, match_st = case
                ref = run_one(vm, inv.ENTRY, (gl, st, blank, slot0, sw, match_st), base, True)
                got = run_one(vm, entry, (gl, st, blank, slot0, sw, match_st), base, False)
                ev_total += len(ref)
                if comparable_events(ref) != comparable_events(got):
                    mismatches.append((case, comparable_events(ref), comparable_events(got)))
            if mismatches:
                print("FAIL first mismatch:", mismatches[0], file=sys.stderr)
                return 1
            results.append({"configuration": label, "cases": len(expanded),
                            "events_compared": ev_total, "mismatches": 0,
                            "candidate_sha256": oracle.sha256(data)})
    print(json.dumps({"PASS": True, "chain": "invalidate_texture.c + life.c + current_settings.c",
                      "settings_stubbed": False, "configs": results}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
