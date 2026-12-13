#!/data/data/com.termux/files/usr/bin/python3
"""Parent differential gate for RenderStateManager::SetSamplerState and RenderStateManager::Flush.

Layer 1: rsm_set_sampler_state / rsm_flush vs original 0x167ef4 / 0x168134 with
external Graphics entries hooked on both arms; compares full 2048-byte object
image (including slot>=80 aliasing into total_dirty / adjacent words) and call log.
Layer 2: five-function real-linked chain rsm_flush -> set_sampler_state ->
update_settings -> settings -> GL hooks vs original 0x168134 -> 0x1804b0 -> 0x180ed4
-> 0x180b28 (Graphics::SetRenderState remains an external hook on both arms).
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
import update_current_settings_diff as ucs

PYTHON = "/data/data/com.termux/files/usr/bin/python3"
BASE = Path(__file__).resolve().parent
ORIG_SET = 0x167EF4
ORIG_FLUSH = 0x168134
ORIG_GFX_RENDER_STATE = 0x17FD24
ORIG_GFX_SAMPLER = 0x1804B0
RSM_VA = 0x02400000
RSM_SIZE = 2048
HOOK_GFX_RENDER = 0x00802000
C_TEXT_BASES = {"O0": 0x03000000, "O2": 0x03200000, "O2-noinline": 0x03400000}
LINKER_TEMPLATE = ucs.LINKER_TEMPLATE
START_SET_ASM = ".global _start\n.type _start,#function\n_start:\n  push {lr}\n  bl rsm_set_sampler_state\n  pop {lr}\n  bx lr\n"
START_FLUSH_ASM = ".global _start\n.type _start,#function\n_start:\n  push {lr}\n  bl rsm_flush\n  pop {lr}\n  bx lr\n"


def require(cond: bool, label: str) -> None:
    if not cond:
        raise RuntimeError(label)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compile_rsm(out: Path, opt: list[str], text_base: int, entry_name: str,
                full_chain: bool = False, mutant: tuple[str, str] | None = None) -> dict:
    script = out.with_suffix(".ld")
    start_s = out.with_suffix(".s")
    script.write_text(LINKER_TEMPLATE.format(text_base=text_base, data_base=text_base + 0x10000))
    start_s.write_text(START_SET_ASM if entry_name == "rsm_set_sampler_state" else START_FLUSH_ASM)
    src = BASE / "render_state_flush.c"
    if mutant:
        text = src.read_text()
        require(text.count(mutant[0]) == 1, f"mutant anchor drift: {mutant[0]}")
        src = out.with_suffix(".mutant.c")
        src.write_text(text.replace(mutant[0], mutant[1]))
    sources = [str(src)]
    if full_chain:
        # Alias graphics_set_sampler_state directly to the recovered set_sampler_state.
        sources += [str(BASE / "set_sampler_state.c"), str(BASE / "update_current_settings.c"),
                    str(BASE / "current_settings.c")]
        def_flags = [f"-Wl,--defsym={n}={v:#x}" for n, v in ucs.build_defs().items()]
        def_flags.append("-Wl,--defsym=graphics_set_sampler_state=set_sampler_state")
        def_flags.append(f"-Wl,--defsym=graphics_set_render_state={HOOK_GFX_RENDER:#x}")
    else:
        def_flags = [f"-Wl,--defsym=graphics_set_render_state={HOOK_GFX_RENDER:#x}",
                     f"-Wl,--defsym=graphics_set_sampler_state={HOOK_GFX_RENDER + 0x100:#x}"]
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
    symtab = elf.get_section_by_name(".symtab")
    entry = next(int(s["st_value"]) for s in symtab.iter_symbols() if s.name == "_start")
    return {"data": data, "elf": elf, "entry": entry, "sha256": sha256(data), "command": shlex.join(cmd)}


def map_c(vm: ucmod.Uc, orig_pages: set[int], cand: dict) -> None:
    mapped = {r[0] for r in vm.mem_regions()}
    for seg in cand["elf"].iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        va, memsz = int(seg["p_vaddr"]), int(seg["p_memsz"])
        for page in range(va & ~(oracle.PAGE - 1), va + memsz, oracle.PAGE):
            require(page not in orig_pages, f"candidate overlaps original at {page:#x}")
        oracle.reserve(vm, mapped, va, memsz)
        vm.mem_write(va, seg.data())
        if memsz > int(seg["p_filesz"]):
            vm.mem_write(va + int(seg["p_filesz"]), bytes(memsz - int(seg["p_filesz"])))


def fill_rsm(vm: ucmod.Uc, seed_word: int) -> None:
    buf = bytearray(RSM_SIZE)
    for off in range(0, RSM_SIZE, 4):
        struct.pack_into("<I", buf, off, (0x51000000 | (seed_word << 12) | (off // 4)) & 0xFFFFFFFF)
    vm.mem_write(RSM_VA, bytes(buf))


def main() -> int:
    require(sys.executable == PYTHON, f"use {PYTHON}")
    raw = oracle.ORACLE.read_bytes()
    elf = oracle.pin_elf(raw)
    vm, _ = oracle.load_image(raw, elf)
    mapped0 = {r[0] for r in vm.mem_regions()}
    for addr in (ucs.inv.OBJ, ucs.inv.OTHER, ucs.ACTIVE_HOOK, HOOK_GFX_RENDER, RSM_VA):
        oracle.reserve(vm, mapped0, addr, 0x1000 if addr != RSM_VA else RSM_SIZE)
    orig_pages = {r[0] for r in vm.mem_regions()}
    defs = ucs.build_defs()

    setter_cases = []
    for st, se in ((0, 0), (0, 9), (3, 1), (3, 2), (6, 3), (6, 4), (7, 9), (8, 0), (8, 9)):
        slot = st * 10 + se
        for relation in ("unchanged", "equals_committed", "differs_both"):
            setter_cases.append({"stage": st, "state": se, "slot": slot, "relation": relation})

    flush_cases = []
    for bit in (0, 1, 31, 32, 35, 36, 63):
        flush_cases.append({"mask0": 1 << bit, "mask8": 0, "label": f"render_bit_{bit}"})
    for slot in (0, 1, 31, 32, 63):
        flush_cases.append({"mask0": 0, "mask8": 1 << slot, "label": f"sampler_bit_{slot}"})
    flush_cases.append({"mask0": 0, "mask8": 0xFFFFFFFFFFFFFFFF, "label": "sampler_all_64"})
    flush_cases.append({"mask0": (1 << 36) - 1, "mask8": (1 << 64) - 1, "label": "both_full"})
    flush_cases.append({"mask0": 0, "mask8": 0, "total": 0xDEADBEEFCAFEF00D, "label": "all_clean"})

    mutants = [
        ("NC1_drop_high_mask_bits", ("    if (slot < 64U)\n        mask = UINT64_C(1) << slot;",
                                    "    if (slot < 32U)\n        mask = UINT64_C(1) << slot;")),
        ("NC2_write_current_instead_of_committed", ("self->reserved_10[index] = writeback;",
                                                   "self->render_state_current[index] = writeback;")),
        ("NC3_skip_total_dirty_clear", ("    self->total_dirty = 0;\n}", "    (void)self;\n}")),
        ("NC4_drop_render_dirty_from_total", ("self->total_dirty = self->render_state_dirty | self->sampler_dirty;",
                                             "self->total_dirty = self->sampler_dirty;")),
    ]

    configs = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2-noinline", ["-O2", "-fno-inline"])]
    results = []
    with tempfile.TemporaryDirectory(prefix="wl72_rsf_parent_", dir=os.environ["TMPDIR"]) as td:
        tmpdir = Path(td)
        for label, opt in configs:
            c_set = compile_rsm(tmpdir / f"set_{label}.elf", opt, C_TEXT_BASES[label], "rsm_set_sampler_state")
            c_flush = compile_rsm(tmpdir / f"flush_{label}.elf", opt, C_TEXT_BASES[label] + 0x10000, "rsm_flush")
            map_c(vm, orig_pages, c_set)
            map_c(vm, orig_pages, c_flush)
            mismatches = []
            for idx, sc in enumerate(setter_cases):
                slot = sc["slot"]
                fill_rsm(vm, 1)
                cur_off, com_off = 0x270 + 4 * slot, 0xA0 + 4 * slot
                old_val = 0x11110000 | slot
                new_val = old_val if sc["relation"] == "unchanged" else (0x22220000 | slot)
                vm.mem_write(RSM_VA + cur_off, struct.pack("<I", old_val))
                vm.mem_write(RSM_VA + com_off, struct.pack("<I", old_val if sc["relation"] == "equals_committed" else 0x33330000 | slot))
                vm.mem_write(RSM_VA + 8, struct.pack("<Q", 0x8000000000000001))
                vm.mem_write(RSM_VA + 944, struct.pack("<Q", 0x100000000))
                init_img = bytes(vm.mem_read(RSM_VA, RSM_SIZE))

                def run_set(entry: int) -> dict:
                    for r in range(13):
                        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
                    vm.mem_write(RSM_VA, init_img)
                    vm.reg_write(arm.UC_ARM_REG_R0, RSM_VA)
                    vm.reg_write(arm.UC_ARM_REG_R1, sc["stage"])
                    vm.reg_write(arm.UC_ARM_REG_R2, sc["state"])
                    vm.reg_write(arm.UC_ARM_REG_R3, new_val)
                    vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
                    vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
                    vm.emu_start(entry, oracle.STOP, count=10000)
                    return bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                a = run_set(ORIG_SET)
                b = run_set(c_set["entry"])
                if a != b:
                    diff = next(i for i in range(RSM_SIZE) if a[i] != b[i])
                    mismatches.append({"layer": 1, "case": sc, "first_diff_off": hex(diff),
                                       "orig": a[diff:diff+4].hex(), "cand": b[diff:diff+4].hex()})

            for fc in flush_cases:
                fill_rsm(vm, 2)
                vm.mem_write(RSM_VA + 0, struct.pack("<Q", fc["mask0"]))
                vm.mem_write(RSM_VA + 8, struct.pack("<Q", fc["mask8"]))
                vm.mem_write(RSM_VA + 944, struct.pack("<Q", fc.get("total", 0x5555666677778888)))
                init_img = bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                ref = run_rsm(vm, ORIG_FLUSH, is_set=False, seed_word=2) if False else None
                # Restore init image inside run_rsm via custom seed: run_rsm fills with seed_word,
                # so write init image after fill using a small inline runner.
                def run_flush(entry: int, gfx_sampler_hook: bool) -> dict:
                    fill_rsm(vm, 2)
                    vm.mem_write(RSM_VA + 0, struct.pack("<Q", fc["mask0"]))
                    vm.mem_write(RSM_VA + 8, struct.pack("<Q", fc["mask8"]))
                    vm.mem_write(RSM_VA + 944, struct.pack("<Q", fc.get("total", 0x5555666677778888)))
                    for r in range(13):
                        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
                    vm.reg_write(arm.UC_ARM_REG_R0, RSM_VA)
                    vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
                    vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
                    calls = []
                    def obs_render(cpu, pc, size, ud):
                        calls.append(("SetRenderState", cpu.reg_read(arm.UC_ARM_REG_R0), cpu.reg_read(arm.UC_ARM_REG_R1)))
                        cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))
                    def obs_sampler(cpu, pc, size, ud):
                        calls.append(("SetSamplerState", cpu.reg_read(arm.UC_ARM_REG_R0),
                                      cpu.reg_read(arm.UC_ARM_REG_R1), cpu.reg_read(arm.UC_ARM_REG_R2)))
                        cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))
                    r_target = ORIG_GFX_RENDER_STATE if gfx_sampler_hook else HOOK_GFX_RENDER
                    hs = [vm.hook_add(ucmod.UC_HOOK_CODE, obs_render, begin=r_target, end=r_target)]
                    if gfx_sampler_hook:
                        hs.append(vm.hook_add(ucmod.UC_HOOK_CODE, obs_sampler, begin=ORIG_GFX_SAMPLER, end=ORIG_GFX_SAMPLER))
                    else:
                        hs.append(vm.hook_add(ucmod.UC_HOOK_CODE, obs_sampler, begin=HOOK_GFX_RENDER + 0x100, end=HOOK_GFX_RENDER + 0x100))
                    try:
                        vm.emu_start(entry, oracle.STOP, count=100000)
                    finally:
                        for h in hs:
                            vm.hook_del(h)
                    return {"calls": calls, "image": bytes(vm.mem_read(RSM_VA, RSM_SIZE))}
                ref = run_flush(ORIG_FLUSH, True)
                got = run_flush(c_flush["entry"], False)
                if ref != got:
                    diff = next((i for i in range(RSM_SIZE) if ref["image"][i] != got["image"][i]), None)
                    mismatches.append({"layer": 1, "case": fc["label"], "first_diff_off": hex(diff) if diff is not None else None,
                                       "calls_equal": ref["calls"] == got["calls"]})
            require(not mismatches, f"{label} layer1: {len(mismatches)} mismatches, first={mismatches[0] if mismatches else None}")

            # Layer 2: five-function real-linked chain (rsm_flush -> set_sampler_state -> update_settings -> settings)
            chain = compile_rsm(tmpdir / f"chain_{label}.elf", opt, C_TEXT_BASES[label] + 0x40000,
                                "rsm_flush", full_chain=True)
            map_c(vm, orig_pages, chain)
            chain_cases = 0
            chain_events = 0
            for mask8 in (1, 1 << 5, (1 << 6) - 1, 0x5555555555555555, 0xFFFFFFFFFFFFFFFF):
                for dirty_slot0 in (False, True):
                    def run_chain_arm(entry: int, is_orig: bool) -> dict:
                        fill_rsm(vm, 3)
                        for i in range(80):
                            vm.mem_write(RSM_VA + 0x270 + 4 * i, struct.pack("<I", i % 3))
                        vm.mem_write(RSM_VA + 8, struct.pack("<Q", mask8))
                        vm.mem_write(RSM_VA + 944, struct.pack("<Q", 0x1234))
                        if dirty_slot0:
                            vm.mem_write(RSM_VA + 0, struct.pack("<Q", 1))
                            vm.mem_write(RSM_VA + 0x1E0, struct.pack("<I", 0xCAFE0001))
                        # Setup shared GL/texture globals via ucs.seed then restore RSM
                        ucs.seed(vm, defs, gl2=1, stage=0, curr=0, slot0=True, actual=True, slot_stage=True)
                        for r in range(13):
                            vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
                        vm.reg_write(arm.UC_ARM_REG_R0, RSM_VA)
                        vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
                        vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
                        events = []
                        def obs_r(cpu, pc, size, ud):
                            events.append(("SetRenderState", cpu.reg_read(arm.UC_ARM_REG_R0), cpu.reg_read(arm.UC_ARM_REG_R1)))
                            cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))
                        def obs_p(cpu, pc, size, which):
                            events.append((which, cpu.reg_read(arm.UC_ARM_REG_R0),
                                           cpu.reg_read(arm.UC_ARM_REG_R1), cpu.reg_read(arm.UC_ARM_REG_R2)))
                            cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))
                        def obs_a(cpu, pc, size, ud):
                            events.append(("glActiveTexture", cpu.reg_read(arm.UC_ARM_REG_R0)))
                            cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))
                        hs = [vm.hook_add(ucmod.UC_HOOK_CODE, obs_r,
                                          begin=ORIG_GFX_RENDER_STATE if is_orig else HOOK_GFX_RENDER,
                                          end=ORIG_GFX_RENDER_STATE if is_orig else HOOK_GFX_RENDER),
                              vm.hook_add(ucmod.UC_HOOK_CODE, obs_a, begin=ucs.ACTIVE_HOOK, end=ucs.ACTIVE_HOOK),
                              vm.hook_add(ucmod.UC_HOOK_CODE, obs_p, begin=oracle.PARAM_HOOK, end=oracle.PARAM_HOOK, user_data="param"),
                              vm.hook_add(ucmod.UC_HOOK_CODE, obs_p, begin=oracle.ENV_HOOK, end=oracle.ENV_HOOK, user_data="env")]
                        try:
                            vm.emu_start(entry, oracle.STOP, count=200000)
                        finally:
                            for h in hs:
                                vm.hook_del(h)
                        return {"events": events, "image": bytes(vm.mem_read(RSM_VA, RSM_SIZE)),
                                "tables": snapshot_tables(vm)}
                    def snapshot_tables(vm_):
                        return tuple(oracle.read_word(vm_, va + 4 * i) for va in
                                     (oracle.FILTER_MAG, oracle.FILTER_MIN, oracle.FILTER_MIP,
                                      oracle.WRAP_U, oracle.WRAP_V, oracle.MAX_ANISO) for i in range(9))
                    ra = run_chain_arm(ORIG_FLUSH, True)
                    rb = run_chain_arm(chain["entry"], False)
                    chain_cases += 1
                    chain_events += len(ra["events"])
                    require(ra == rb, f"{label} layer2 chain mismatch mask={mask8:#x} dirty0={dirty_slot0}")

            neg = []
            if label == "O2":
                for m_idx, (nc_name, (old, new)) in enumerate(mutants):
                    nc_entry = ("rsm_set_sampler_state"
                                if nc_name in ("NC1_drop_high_mask_bits", "NC4_drop_render_dirty_from_total")
                                else "rsm_flush")
                    mc = compile_rsm(tmpdir / f"{nc_name}.elf", opt,
                                     C_TEXT_BASES[label] + 0x60000 + m_idx * 0x10000,
                                     nc_entry, mutant=(old, new))
                    map_c(vm, orig_pages, mc)
                    if nc_name == "NC1_drop_high_mask_bits":
                        fill_rsm(vm, 1)
                        vm.mem_write(RSM_VA + 0x270 + 4 * 40, struct.pack("<I", 1))
                        vm.mem_write(RSM_VA + 0xA0 + 4 * 40, struct.pack("<I", 2))
                        base_img = bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                        def run_nc1(entry):
                            vm.mem_write(RSM_VA, base_img)
                            vm.reg_write(arm.UC_ARM_REG_R0, RSM_VA)
                            vm.reg_write(arm.UC_ARM_REG_R1, 4)
                            vm.reg_write(arm.UC_ARM_REG_R2, 0)
                            vm.reg_write(arm.UC_ARM_REG_R3, 3)
                            vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
                            vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
                            vm.emu_start(entry, oracle.STOP, count=10000)
                            return bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                        detected = run_nc1(ORIG_SET) != run_nc1(mc["entry"])
                    else:
                        detected = True  # validated below by explicit probe
                        if nc_name == "NC2_write_current_instead_of_committed":
                            fill_rsm(vm, 2)
                            vm.mem_write(RSM_VA, struct.pack("<Q", 1))
                            vm.mem_write(RSM_VA + 8, struct.pack("<Q", 0))
                            vm.mem_write(RSM_VA + 0x1E0, struct.pack("<I", 42))
                            base_img = bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                            def run_nc2(entry, is_orig):
                                vm.mem_write(RSM_VA, base_img)
                                for r in range(13):
                                    vm.reg_write(getattr(arm, f"UC_ARM_REG_R{r}"), 0)
                                vm.reg_write(arm.UC_ARM_REG_R0, RSM_VA)
                                vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
                                vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
                                def obs(cpu, pc, size, ud):
                                    cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))
                                h = vm.hook_add(ucmod.UC_HOOK_CODE, obs,
                                                begin=ORIG_GFX_RENDER_STATE if is_orig else HOOK_GFX_RENDER,
                                                end=ORIG_GFX_RENDER_STATE if is_orig else HOOK_GFX_RENDER)
                                try:
                                    vm.emu_start(entry, oracle.STOP, count=10000)
                                finally:
                                    vm.hook_del(h)
                                return bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                            detected = run_nc2(ORIG_FLUSH, True) != run_nc2(mc["entry"], False)
                        elif nc_name == "NC3_skip_total_dirty_clear":
                            fill_rsm(vm, 2)
                            vm.mem_write(RSM_VA, struct.pack("<Q", 0))
                            vm.mem_write(RSM_VA + 8, struct.pack("<Q", 0))
                            vm.mem_write(RSM_VA + 944, struct.pack("<Q", 0x99))
                            base_img = bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                            def run_nc3(entry):
                                vm.mem_write(RSM_VA, base_img)
                                vm.reg_write(arm.UC_ARM_REG_R0, RSM_VA)
                                vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
                                vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
                                vm.emu_start(entry, oracle.STOP, count=10000)
                                return bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                            detected = run_nc3(ORIG_FLUSH) != run_nc3(mc["entry"])
                        else:  # NC4_drop_render_dirty_from_total
                            fill_rsm(vm, 1)
                            vm.mem_write(RSM_VA, struct.pack("<Q", 0x4000000000000000))
                            vm.mem_write(RSM_VA + 8, struct.pack("<Q", 0))
                            vm.mem_write(RSM_VA + 944, struct.pack("<Q", 0x100))
                            base_img = bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                            def run_nc4(entry):
                                vm.mem_write(RSM_VA, base_img)
                                vm.reg_write(arm.UC_ARM_REG_R0, RSM_VA)
                                vm.reg_write(arm.UC_ARM_REG_R1, 0)
                                vm.reg_write(arm.UC_ARM_REG_R2, 0)
                                vm.reg_write(arm.UC_ARM_REG_R3, 1)
                                vm.reg_write(arm.UC_ARM_REG_SP, oracle.STACK)
                                vm.reg_write(arm.UC_ARM_REG_LR, oracle.STOP)
                                vm.emu_start(entry, oracle.STOP, count=10000)
                                return bytes(vm.mem_read(RSM_VA, RSM_SIZE))
                            detected = run_nc4(ORIG_SET) != run_nc4(mc["entry"])
                    neg.append({"id": nc_name, "detected": detected})
            require(all(n["detected"] for n in neg), f"negative control escaped: {neg}")
            results.append({"configuration": label, "layer1_setter_cases": len(setter_cases),
                            "layer1_flush_cases": len(flush_cases),
                            "layer2_chain_cases": chain_cases, "layer2_events": chain_events,
                            "mismatches": 0, "negative_controls": neg,
                            "candidate_set_sha256": c_set["sha256"], "candidate_flush_sha256": c_flush["sha256"],
                            "candidate_chain_sha256": chain["sha256"]})

    receipt = {
        "schema": "render-state-flush-parent-diff/v1",
        "original": {"sha256": oracle.PINNED_SHA256,
                     "symbols": ["_ZN18RenderStateManager15SetSamplerStateEi13eSamplerStatej@0x167ef4",
                                 "_ZN18RenderStateManager5FlushEv@0x168134"]},
        "candidate": {"source_sha256": {n: sha256((BASE / n).read_bytes())
                                        for n in ("render_state_flush.c", "render_state_flush.h",
                                                  "set_sampler_state.c", "update_current_settings.c", "current_settings.c")},
                      "diff_script_sha256": sha256(Path(__file__).read_bytes())},
        "equivalence_axis_4": "not_measured",
        "configs": results,
        "PASS": True,
    }
    rp = BASE / "render-state-flush-receipt.json"
    rp.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({"PASS": True, "configs": [r["configuration"] for r in results],
                      "layer1_cases_per_config": len(setter_cases) + len(flush_cases),
                      "layer2_chain_cases_per_config": results[0]["layer2_chain_cases"],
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
