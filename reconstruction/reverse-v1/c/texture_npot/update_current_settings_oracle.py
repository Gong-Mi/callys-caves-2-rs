#!/data/data/com.termux/files/usr/bin/python3
"""Execute UpdateCurrentTextureSettings from pinned ARMv7 bytes in Unicorn.

This independent observation arm executes the original caller instructions. The
internal _SetCurrentTextureSettings callee is observed at its entry and returned
from by a boundary hook; FuncPtr_glActiveTexture is redirected to a synthetic
callback. No C translation or translated implementation is imported or read.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import os
import platform
import struct
import sys
from pathlib import Path
from typing import Any

import unicorn as ucmod
from elftools.elf.elffile import ELFFile
from unicorn import arm_const as arm

ORACLE = Path("/data/data/com.termux/files/home/cally-oracle/libyoyo.so")
PINNED_SHA256 = "3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a"
ENTRY = 0x180ED4
ENTRY_SIZE = 196
SETTINGS = 0x180B28
PIC_BASE = 0x3F1C58
USING_GL2 = 0x3F26DC
LAST_TEXTURES = 0x4A2F28
LAST_ACTUAL = 0x4A2F24
CURR_STAGE = 0x4A2F20
ACTIVE_TEXTURE_SLOT = 0x479AC0

STOP = 0x02000000
STACK = 0x02100800
STACK_BASE = 0x02100000
STACK_SIZE = 0x3000
OBJECT = 0x02300000
GL_HOOK = 0x00801000
PAGE = 0x1000
MASK32 = 0xFFFFFFFF
GL_TEXTURE0 = 0x84C0

GLOBAL_RANGES = (
    ("g_UsingGL2", USING_GL2, USING_GL2 + 4),
    ("g_CurrActiveTexture", CURR_STAGE, CURR_STAGE + 4),
    ("_pLastActualTexture", LAST_ACTUAL, LAST_ACTUAL + 4),
    ("_pLastTexture", LAST_TEXTURES, LAST_TEXTURES + 32),
    ("FuncPtr_glActiveTexture", ACTIVE_TEXTURE_SLOT, ACTIVE_TEXTURE_SLOT + 4),
)


def require(condition: bool, label: str) -> None:
    if not condition:
        raise RuntimeError(label)


def u32(value: int) -> int:
    return value & MASK32


def hx(value: int) -> str:
    return f"0x{u32(value):08x}"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def va_file_offset(elf: ELFFile, va: int, size: int = 4) -> int:
    for seg in elf.iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        lo = int(seg["p_vaddr"])
        hi = lo + int(seg["p_filesz"])
        if lo <= va and va + size <= hi:
            return int(seg["p_offset"]) + va - lo
    raise ValueError(f"VA {va:#x}+{size:#x} is not file-backed")


def file_word(raw: bytes, elf: ELFFile, va: int) -> int:
    return struct.unpack_from("<I", raw, va_file_offset(elf, va, 4))[0]


def decode_a32_branch(word: int, site: int) -> tuple[int, bool] | None:
    if (word & 0x0E000000) != 0x0A000000 or (word >> 28) == 0xF:
        return None
    imm24 = word & 0x00FFFFFF
    if imm24 & 0x00800000:
        imm24 -= 1 << 24
    return u32(site + 8 + (imm24 << 2)), bool(word & 0x01000000)


def pin_elf(raw: bytes) -> tuple[ELFFile, dict[str, Any]]:
    digest = sha256(raw)
    require(digest == PINNED_SHA256, f"pinned ELF SHA-256 mismatch: {digest}")
    elf = ELFFile(io.BytesIO(raw))
    require(elf.elfclass == 32, "expected ELF32")
    require(elf.header["e_machine"] == "EM_ARM", "expected EM_ARM")
    require(elf.little_endian, "expected little-endian ELF")
    dynsym = elf.get_section_by_name(".dynsym")
    require(dynsym is not None, "missing .dynsym")

    target = dynsym.get_symbol_by_name("_Z28UpdateCurrentTextureSettingsi") or []
    require(len(target) == 1, "target symbol count")
    symbol = target[0]
    require(int(symbol["st_value"]) == ENTRY, "target symbol VA mismatch")
    require(int(symbol["st_size"]) == ENTRY_SIZE, "target symbol size mismatch")

    symbol_pins = {
        "g_UsingGL2": USING_GL2,
        "_pLastTexture": LAST_TEXTURES,
        "_pLastActualTexture": LAST_ACTUAL,
        "g_CurrActiveTexture": CURR_STAGE,
        "FuncPtr_glActiveTexture": ACTIVE_TEXTURE_SLOT,
    }
    resolved: dict[str, str] = {}
    for name, expected_va in symbol_pins.items():
        found = dynsym.get_symbol_by_name(name) or []
        require(len(found) == 1, f"global symbol count: {name}")
        actual_va = int(found[0]["st_value"])
        require(actual_va == expected_va, f"global symbol VA {name}: {actual_va:#x}")
        resolved[name] = hx(actual_va)

    direct_edges = []
    for site, expected_target, expected_link, label in (
        (0x180F20, SETTINGS, True, "settings BL"),
        (0x180F7C, SETTINGS, False, "settings tail B"),
    ):
        branch = decode_a32_branch(file_word(raw, elf, site), site)
        require(branch == (expected_target, expected_link),
                f"{label} raw-instruction edge mismatch: {branch}")
        direct_edges.append({"site": hx(site), "target": hx(branch[0]),
                             "kind": "BL" if branch[1] else "B (tail)"})

    va_file_offset(elf, ENTRY, ENTRY_SIZE)
    return elf, {
        "sha256": digest,
        "class": "ELF32",
        "machine": "EM_ARM",
        "little_endian": True,
        "target": {"name": "_Z28UpdateCurrentTextureSettingsi",
                   "va": hx(ENTRY), "size": ENTRY_SIZE},
        "global_symbols": resolved,
        "direct_internal_edges": direct_edges,
        "entry_code_sha256": sha256(raw[va_file_offset(elf, ENTRY, ENTRY_SIZE):
                                             va_file_offset(elf, ENTRY, ENTRY_SIZE) + ENTRY_SIZE]),
    }


def reserve(vm: ucmod.Uc, mapped: set[int], va: int, size: int) -> None:
    first = va & ~(PAGE - 1)
    end = (va + size + PAGE - 1) & ~(PAGE - 1)
    page = first
    while page < end:
        if page in mapped:
            page += PAGE
            continue
        run_start = page
        while page < end and page not in mapped:
            page += PAGE
        run_size = page - run_start
        try:
            vm.mem_map(run_start, run_size)
        except Exception as exc:
            raise RuntimeError(f"mem_map failed at {run_start:#x}+{run_size:#x} for requested range {va:#x}+{size:#x}: {exc}") from exc
        mapped.update(range(run_start, page, PAGE))


def load_image(raw: bytes, elf: ELFFile) -> tuple[ucmod.Uc, dict[str, Any]]:
    vm = ucmod.Uc(ucmod.UC_ARCH_ARM, ucmod.UC_MODE_ARM)
    vm.ctl_set_cpu_model(arm.UC_CPU_ARM_CORTEX_A15)
    vm.reg_write(arm.UC_ARM_REG_C1_C0_2, 0x00F00000)
    vm.reg_write(arm.UC_ARM_REG_FPEXC, 0x40000000)
    mapped: set[int] = set()
    segments = []
    for seg in elf.iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        va = int(seg["p_vaddr"])
        filesz = int(seg["p_filesz"])
        memsz = int(seg["p_memsz"])
        reserve(vm, mapped, va, memsz)
        vm.mem_write(va, seg.data())
        if memsz > filesz:
            vm.mem_write(va + filesz, bytes(memsz - filesz))
        segments.append({"va": hx(va), "filesz": filesz, "memsz": memsz})

    relative_count = 0
    for section in elf.iter_sections():
        if section.header["sh_type"] not in ("SHT_REL", "SHT_RELA"):
            continue
        for rel in section.iter_relocations():
            if int(rel["r_info_type"]) != 23:  # R_ARM_RELATIVE
                continue
            target_va = int(rel["r_offset"])
            if "r_addend" in rel.entry:
                addend = int(rel.entry["r_addend"])
            else:
                addend = struct.unpack("<I", vm.mem_read(target_va, 4))[0]
            vm.mem_write(target_va, struct.pack("<I", u32(addend)))
            relative_count += 1

    for va, size in ((STOP, PAGE), (GL_HOOK, PAGE), (OBJECT, PAGE),
                     (STACK_BASE, STACK_SIZE)):
        reserve(vm, mapped, va, size)
    vm.mem_write(GL_HOOK, struct.pack("<I", 0xE12FFF1E))  # ARM bx lr
    return vm, {"segments": segments, "relative_relocations": relative_count,
                "load_bias": 0, "mapped_pages": len(mapped),
                "stack": {"base": hx(STACK_BASE), "size": STACK_SIZE,
                          "initial_sp": hx(STACK)}}


def global_fields(address: int, size: int) -> list[str]:
    end = address + size
    result: list[str] = []
    for name, lo, hi in GLOBAL_RANGES:
        if address < hi and lo < end:
            if name == "_pLastTexture":
                first = max(address, lo)
                last = min(end, hi) - 1
                indices = range((first - lo) // 4, (last - lo) // 4 + 1)
                result.extend(f"_pLastTexture[{i}]" for i in indices)
            else:
                result.append(name)
    return result


def state_snapshot(vm: ucmod.Uc) -> dict[str, Any]:
    def word(address: int) -> int:
        return struct.unpack("<I", vm.mem_read(address, 4))[0]
    return {
        "g_UsingGL2": word(USING_GL2),
        "g_CurrActiveTexture": word(CURR_STAGE),
        "_pLastActualTexture": hx(word(LAST_ACTUAL)),
        "_pLastTexture": [hx(word(LAST_TEXTURES + 4 * i)) for i in range(8)],
        "FuncPtr_glActiveTexture": hx(word(ACTIVE_TEXTURE_SLOT)),
    }


def write_global(vm: ucmod.Uc, address: int, value: int,
                 timeline: list[dict[str, Any]], next_seq: list[int],
                 pc: int, actor: str, reason: str) -> None:
    old = struct.unpack("<I", vm.mem_read(address, 4))[0]
    vm.mem_write(address, struct.pack("<I", u32(value)))
    next_seq[0] += 1
    timeline.append({"seq": next_seq[0], "type": "hook_global_write",
                     "pc": hx(pc), "actor": actor, "reason": reason,
                     "field": global_fields(address, 4), "address": hx(address),
                     "old": hx(old), "new": hx(value)})


def build_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    # The first required Cartesian product. Stage 3 is held fixed; slot 3 is
    # non-NULL so the named slot-0 and last-actual dimensions stay independent.
    for mode, slot0, actual in itertools.product((0, 1, 2), (0, OBJECT), (0, OBJECT)):
        slots = [0] * 8
        slots[0] = slot0
        slots[3] = OBJECT
        cases.append({
            "case_id": f"mode:{mode}:slot0:{slot0 != 0}:actual:{actual != 0}",
            "category": "mode_slot0_actual_matrix", "stage": 3,
            "g_UsingGL2": mode, "last_textures": slots,
            "last_actual": actual, "curr_stage": 3, "mutations": [],
        })

    # For stages other than zero, slot 0 remains non-NULL as the common gate;
    # at stage zero the tested slot is slot 0 itself.
    for stage, same, stage_nonnull in itertools.product((0, 1, 3, 7), (True, False), (False, True)):
        slots = [OBJECT] * 8
        slots[stage] = OBJECT if stage_nonnull else 0
        curr = stage if same else (stage + 1) % 8
        cases.append({
            "case_id": f"stage:{stage}:curr:{'same' if same else 'different'}:slot:{int(stage_nonnull)}",
            "category": "stage_current_last_texture_matrix", "stage": stage,
            "g_UsingGL2": 1, "last_textures": slots,
            "last_actual": OBJECT, "curr_stage": curr, "mutations": [],
        })

    # Mutate g_UsingGL2 inside the first settings() entry, before returning to
    # the original caller instructions.
    for before, after, label in ((0, 1, "0_to_1"), (0, 2, "0_to_2"), (1, 0, "1_to_0")):
        cases.append({
            "case_id": f"settings_mutation:{label}",
            "category": "settings_mutation_probe", "stage": 3,
            "g_UsingGL2": before, "last_textures": [OBJECT] * 8,
            "last_actual": OBJECT, "curr_stage": 3,
            "mutations": [{"trigger": "first_settings_entry", "field": "g_UsingGL2",
                           "to": after}],
        })

    # Change the cached active stage during the first GL callback. The two
    # complementary pointer layouts make the post-callback array index and its
    # effect on settings() independently visible.
    for suffix, slot3, slot4 in (("slot3_nonnull_slot4_null", OBJECT, 0),
                                 ("slot3_null_slot4_nonnull", 0, OBJECT)):
        slots = [OBJECT] * 8
        slots[3] = slot3
        slots[4] = slot4
        cases.append({
            "case_id": f"gl_callback_mutation:stage3_to4:{suffix}",
            "category": "gl_callback_stage_mutation_probe", "stage": 3,
            "g_UsingGL2": 1, "last_textures": slots,
            "last_actual": OBJECT, "curr_stage": 2,
            "mutations": [{"trigger": "first_glActiveTexture_entry",
                           "field": "g_CurrActiveTexture", "to": 4}],
        })
    return cases


def input_record(spec: dict[str, Any]) -> dict[str, Any]:
    muts = []
    for mutation in spec["mutations"]:
        muts.append({"trigger": mutation["trigger"], "field": mutation["field"],
                     "to": hx(mutation["to"])})
    return {
        "stage_R0": spec["stage"],
        "g_UsingGL2": spec["g_UsingGL2"],
        "_pLastTexture_u32": [hx(x) for x in spec["last_textures"]],
        "_pLastActualTexture": hx(spec["last_actual"]),
        "g_CurrActiveTexture_initial": spec["curr_stage"],
        "callback_mutations": muts,
    }


def run_case(raw: bytes, elf: ELFFile, spec: dict[str, Any]) -> dict[str, Any]:
    vm, mapping = load_image(raw, elf)
    vm.mem_write(USING_GL2, struct.pack("<I", spec["g_UsingGL2"]))
    vm.mem_write(CURR_STAGE, struct.pack("<I", spec["curr_stage"]))
    vm.mem_write(LAST_ACTUAL, struct.pack("<I", u32(spec["last_actual"])))
    vm.mem_write(LAST_TEXTURES, struct.pack("<8I", *(u32(x) for x in spec["last_textures"])))
    vm.mem_write(ACTIVE_TEXTURE_SLOT, struct.pack("<I", GL_HOOK))
    vm.mem_write(OBJECT, bytes(PAGE))
    vm.mem_write(STACK_BASE, bytes(STACK_SIZE))

    for i in range(13):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{i}"), 0)
    vm.reg_write(arm.UC_ARM_REG_R0, spec["stage"])
    vm.reg_write(arm.UC_ARM_REG_R4, PIC_BASE)
    vm.reg_write(arm.UC_ARM_REG_SP, STACK)
    vm.reg_write(arm.UC_ARM_REG_LR, STOP)
    vm.reg_write(arm.UC_ARM_REG_FPSCR, 0)
    vm.reg_write(arm.UC_ARM_REG_FPEXC, 0x40000000)

    timeline: list[dict[str, Any]] = []
    seq = [0]
    settings_calls: list[dict[str, Any]] = []
    gl_calls: list[dict[str, Any]] = []
    mutations: list[dict[str, Any]] = []
    mutation_done: set[str] = set()

    def event(kind: str, **details: Any) -> int:
        seq[0] += 1
        timeline.append({"seq": seq[0], "type": kind, **details})
        return seq[0]

    event("initial_state", state=state_snapshot(vm), stage_R0=spec["stage"])

    def memory_observer(cpu: ucmod.Uc, access: int, address: int,
                        size: int, value: int, _user: Any) -> None:
        fields = global_fields(address, size)
        if not fields:
            return
        old_bytes = bytes(cpu.mem_read(address, size))
        old_value = int.from_bytes(old_bytes, "little")
        if access == ucmod.UC_MEM_READ:
            event("global_read", pc=hx(cpu.reg_read(arm.UC_ARM_REG_PC)),
                  address=hx(address), size=size, fields=fields, value=hx(old_value))
        elif access == ucmod.UC_MEM_WRITE:
            event("global_write", pc=hx(cpu.reg_read(arm.UC_ARM_REG_PC)),
                  address=hx(address), size=size, fields=fields,
                  old=hx(old_value), new=hx(value))

    def settings_observer(cpu: ucmod.Uc, pc: int, _size: int, _user: Any) -> None:
        lr = cpu.reg_read(arm.UC_ARM_REG_LR)
        origin = ({0x180F24: "BL@0x180f20", STOP: "tail B@0x180f7c"}.get(lr, "other"))
        call = {
            "index": len(settings_calls) + 1,
            "entry_pc": hx(pc),
            "return_lr": hx(lr),
            "origin": origin,
            "registers": {f"r{i}": hx(cpu.reg_read(getattr(arm, f"UC_ARM_REG_R{i}")))
                          for i in range(4)},
            "sp": hx(cpu.reg_read(arm.UC_ARM_REG_SP)),
            "state_at_entry": state_snapshot(cpu),
        }
        settings_calls.append(call)
        enter_seq = event("settings_entry", **call)
        mutation = next((m for m in spec["mutations"]
                         if m["trigger"] == "first_settings_entry"), None)
        if mutation is not None and mutation["trigger"] not in mutation_done:
            mutation_done.add(mutation["trigger"])
            old = struct.unpack("<I", cpu.mem_read(USING_GL2, 4))[0]
            write_global(cpu, USING_GL2, mutation["to"], timeline, seq, pc,
                         "settings_hook", "first_settings_entry")
            item = {"trigger": mutation["trigger"], "field": mutation["field"],
                    "from": old, "to": mutation["to"], "event_seq": seq[0]}
            mutations.append(item)
        exit_seq = event("settings_stub_return", call_index=call["index"],
                         pc=hx(pc), return_pc=hx(lr))
        call["entry_event_seq"] = enter_seq
        call["return_event_seq"] = exit_seq
        cpu.reg_write(arm.UC_ARM_REG_PC, lr)

    def gl_observer(cpu: ucmod.Uc, pc: int, _size: int, _user: Any) -> None:
        lr = cpu.reg_read(arm.UC_ARM_REG_LR)
        arg0 = cpu.reg_read(arm.UC_ARM_REG_R0)
        curr_before = struct.unpack("<I", cpu.mem_read(CURR_STAGE, 4))[0]
        call = {
            "index": len(gl_calls) + 1,
            "entry_pc": hx(pc),
            "caller_pc": hx(u32(lr - 4)),
            "return_lr": hx(lr),
            "function": "FuncPtr_glActiveTexture",
            "arguments": {"r0_enum": hx(arg0),
                          "stage": arg0 - GL_TEXTURE0 if GL_TEXTURE0 <= arg0 < GL_TEXTURE0 + 8 else None},
            "g_CurrActiveTexture_at_entry": curr_before,
            "g_UsingGL2_at_entry": struct.unpack("<I", cpu.mem_read(USING_GL2, 4))[0],
        }
        gl_calls.append(call)
        call["entry_event_seq"] = event("glActiveTexture_entry", **call)
        mutation = next((m for m in spec["mutations"]
                         if m["trigger"] == "first_glActiveTexture_entry"), None)
        if mutation is not None and mutation["trigger"] not in mutation_done:
            mutation_done.add(mutation["trigger"])
            old = struct.unpack("<I", cpu.mem_read(CURR_STAGE, 4))[0]
            write_global(cpu, CURR_STAGE, mutation["to"], timeline, seq, pc,
                         "glActiveTexture_hook", "first_glActiveTexture_entry")
            item = {"trigger": mutation["trigger"], "field": mutation["field"],
                    "from": old, "to": mutation["to"], "event_seq": seq[0]}
            mutations.append(item)
        call["return_event_seq"] = event("glActiveTexture_stub_return",
                                         call_index=call["index"],
                                         pc=hx(pc), return_pc=hx(lr))
        cpu.reg_write(arm.UC_ARM_REG_PC, lr)

    mem_hook = vm.hook_add(ucmod.UC_HOOK_MEM_READ | ucmod.UC_HOOK_MEM_WRITE,
                           memory_observer)
    settings_hook = vm.hook_add(ucmod.UC_HOOK_CODE, settings_observer,
                                begin=SETTINGS, end=SETTINGS)
    gl_hook = vm.hook_add(ucmod.UC_HOOK_CODE, gl_observer,
                          begin=GL_HOOK, end=GL_HOOK)
    try:
        try:
            vm.emu_start(ENTRY, STOP, count=10000)
        except ucmod.UcError as exc:
            raise RuntimeError({"case": spec["case_id"], "uc_error": str(exc),
                                "pc": hx(vm.reg_read(arm.UC_ARM_REG_PC)),
                                "timeline_tail": timeline[-20:]}) from exc
    finally:
        vm.hook_del(mem_hook)
        vm.hook_del(settings_hook)
        vm.hook_del(gl_hook)

    final_pc = vm.reg_read(arm.UC_ARM_REG_PC)
    final_sp = vm.reg_read(arm.UC_ARM_REG_SP)
    require(final_pc == STOP, f"{spec['case_id']}: did not return to sentinel ({final_pc:#x})")
    require(final_sp == STACK, f"{spec['case_id']}: stack imbalance ({final_sp:#x})")
    require(len(mutations) == len(spec["mutations"]),
            f"{spec['case_id']}: requested mutation trigger was not reached")

    post_settings_reads: list[dict[str, Any]] = []
    if spec["category"] == "settings_mutation_probe":
        first_return = next((x["return_event_seq"] for x in settings_calls), None)
        if first_return is not None:
            post_settings_reads = [
                {"seq": x["seq"], "pc": x["pc"], "value": x["value"]}
                for x in timeline if x["type"] == "global_read" and
                x["seq"] > first_return and "g_UsingGL2" in x["fields"]
            ]

    post_callback_array_reads: list[dict[str, Any]] = []
    if spec["category"] == "gl_callback_stage_mutation_probe":
        mutation_event_seq = next((m["event_seq"] for m in mutations), None)
        if mutation_event_seq is not None:
            post_callback_array_reads = [
                {"seq": x["seq"], "pc": x["pc"], "address": x["address"],
                 "fields": x["fields"], "value": x["value"]}
                for x in timeline if x["type"] == "global_read" and
                x["seq"] > mutation_event_seq and
                any(field.startswith("_pLastTexture[") for field in x["fields"])
            ]

    return {
        "case_id": spec["case_id"],
        "category": spec["category"],
        "input": input_record(spec),
        "settings_calls": settings_calls,
        "settings_call_count": len(settings_calls),
        "glActiveTexture_calls": gl_calls,
        "glActiveTexture_call_count": len(gl_calls),
        "callback_mutations": mutations,
        "post_settings_g_UsingGL2_reads": post_settings_reads,
        "post_callback_pLastTexture_reads": post_callback_array_reads,
        "final_state": state_snapshot(vm),
        "return": {"pc": hx(final_pc), "sp": hx(final_sp)},
        "mapping": mapping,
        "timeline": timeline,
    }


def exit_code_for(fatal_error: str | None, failed_checks: int) -> int:
    return 1 if fatal_error or failed_checks else 0


def derive_checks(cases: list[dict[str, Any]], records: list[dict[str, Any]],
                  repeat_equal: bool, repeat_sha: tuple[str, str] | None) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    by_id = {r["case_id"]: r for r in records}
    matrix = [r for r in records if r["category"] == "mode_slot0_actual_matrix"]
    observed_modes = {(r["input"]["g_UsingGL2"],
                       int(r["input"]["_pLastTexture_u32"][0], 16),
                       int(r["input"]["_pLastActualTexture"], 16)) for r in matrix}
    expected_modes = set(itertools.product((0, 1, 2), (0, OBJECT), (0, OBJECT)))
    checks.append({"name": "mode_slot0_last_actual_cartesian_coverage",
                   "passed": len(matrix) == 12 and observed_modes == expected_modes,
                   "cases": len(matrix), "expected_cases": 12,
                   "observed_vectors": len(observed_modes)})

    stage_rows = [r for r in records if r["category"] == "stage_current_last_texture_matrix"]
    observed_stage = set()
    for r in stage_rows:
        inp = r["input"]
        stage = inp["stage_R0"]
        observed_stage.add((stage, inp["g_CurrActiveTexture_initial"] == stage,
                            int(inp["_pLastTexture_u32"][stage], 16) != 0))
    expected_stage = set(itertools.product((0, 1, 3, 7), (True, False), (False, True)))
    checks.append({"name": "stage_current_last_texture_cartesian_coverage",
                   "passed": len(stage_rows) == 16 and observed_stage == expected_stage,
                   "cases": len(stage_rows), "expected_cases": 16,
                   "observed_vectors": len(observed_stage)})

    mutation_rows = [r for r in records if r["category"] == "settings_mutation_probe"]
    expected_mutations = {"settings_mutation:0_to_1": (0, 1),
                          "settings_mutation:0_to_2": (0, 2),
                          "settings_mutation:1_to_0": (1, 0)}
    mutation_ok = len(mutation_rows) == 3
    mutation_details = []
    for case_id, (before, after) in expected_mutations.items():
        row = by_id.get(case_id)
        ok = bool(row and row["settings_call_count"] >= 1 and
                  row["callback_mutations"] and
                  row["callback_mutations"][0]["from"] == before and
                  row["callback_mutations"][0]["to"] == after)
        mutation_ok = mutation_ok and ok
        mutation_details.append({"case_id": case_id, "passed": ok,
                                 "settings_calls": row["settings_call_count"] if row else 0,
                                 "post_return_g_UsingGL2_reads":
                                     len(row["post_settings_g_UsingGL2_reads"]) if row else 0,
                                 "settings_calls_after_first":
                                     max(0, row["settings_call_count"] - 1) if row else 0,
                                 "gl_calls": row["glActiveTexture_call_count"] if row else 0})
    checks.append({"name": "g_UsingGL2_mutation_during_first_settings_call",
                   "passed": mutation_ok, "probes": mutation_details})

    callback_ids = {
        "gl_callback_mutation:stage3_to4:slot3_nonnull_slot4_null": (0, 0),
        "gl_callback_mutation:stage3_to4:slot3_null_slot4_nonnull": (OBJECT, 1),
    }
    callback_details = []
    callback_ok = True
    for case_id, (selected_pointer, expected_settings_count) in callback_ids.items():
        row = by_id.get(case_id)
        mutation = row["callback_mutations"] if row else []
        reads = row["post_callback_pLastTexture_reads"] if row else []
        selected = [x for x in reads if "_pLastTexture[4]" in x["fields"]]
        ok = bool(row and row["glActiveTexture_call_count"] >= 1 and
                  len(mutation) == 1 and mutation[0]["from"] == 3 and
                  mutation[0]["to"] == 4 and selected and
                  int(selected[0]["value"], 16) == selected_pointer and
                  row["settings_call_count"] == expected_settings_count)
        callback_ok = callback_ok and ok
        callback_details.append({"case_id": case_id, "passed": ok,
                                 "post_mutation_stage4_reads": selected,
                                 "settings_calls": row["settings_call_count"] if row else 0,
                                 "expected_settings_calls": expected_settings_count,
                                 "settings_origins": [x["origin"] for x in row["settings_calls"]] if row else []})
    checks.append({"name": "gl_callback_stage_mutation_selects_current_index_and_controls_settings",
                   "passed": callback_ok, "probes": callback_details})

    returns_ok = all(r["return"] == {"pc": hx(STOP), "sp": hx(STACK)} for r in records)
    checks.append({"name": "all_original_entries_return_to_stop_with_balanced_stack",
                   "passed": returns_ok, "completed_cases": len(records)})

    unique_ids = len({r["case_id"] for r in records}) == len(records) == len(cases)
    checks.append({"name": "case_ids_unique_and_every_declared_case_executed",
                   "passed": unique_ids, "declared_cases": len(cases),
                   "recorded_cases": len(records)})

    checks.append({"name": "same_input_repeat_has_identical_full_trace",
                   "passed": repeat_equal,
                   "first_trace_sha256": repeat_sha[0] if repeat_sha else None,
                   "repeat_trace_sha256": repeat_sha[1] if repeat_sha else None})
    checks.append({"name": "every_requested_mutation_trigger_was_observed",
                   "passed": all(len(r["callback_mutations"]) == len(next(
                       c["mutations"] for c in cases if c["case_id"] == r["case_id"]))
                       for r in records), "cases": len(records)})
    return checks


def out_path_from(value: str | None) -> Path:
    scratch = Path(os.environ.get(
        "TMPDIR", "/data/data/com.termux/files/home/.hermes/cache/scratch")).resolve()
    out = (Path(value).expanduser() if value else
           scratch / "wl72_ucs_b_update_current_settings_trace.json").resolve()
    try:
        out.relative_to(scratch)
    except ValueError as exc:
        raise ValueError(f"--out must be under TMPDIR ({scratch})") from exc
    require(out.name.startswith("wl72_ucs_b_"),
            "--out basename must start with wl72_ucs_b_")
    return out


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", help="JSON trajectory path under $TMPDIR/wl72_ucs_b_*")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    out = out_path_from(args.out)
    report: dict[str, Any] = {
        "schema": "update-current-settings-oracle/v1",
        "evidence": "pinned ARMv7 original instructions executed in Unicorn; no translated C read/imported",
        "boundary_notes": [
            "The caller at 0x180ed4 runs as original machine code.",
            "At 0x180b28, the settings callee is observed on entry and returned from by a transparent boundary hook; its body is not executed in this oracle.",
            "FuncPtr_glActiveTexture is redirected to a synthetic ARM hook at 0x00801000; the hook records R0 and returns to LR.",
            "Host-side callback writes are logged explicitly because Unicorn memory hooks do not report host writes.",
        ],
        "elf": str(ORACLE),
        "runtime": {"python": platform.python_version(), "python_executable": sys.executable,
                    "unicorn": ucmod.__version__,
                    "elftools": __import__("elftools").__version__,
                    "architecture": "ARMv7 ARM state"},
        "identity": None,
        "case_count": 0,
        "self_checks": [],
        "self_checks_passed": 0,
        "self_checks_failed": 0,
        "fatal_error": None,
        "cases": [],
    }
    try:
        raw = ORACLE.read_bytes()
        elf, identity = pin_elf(raw)
        report["identity"] = identity
        report["runtime"]["mapping"] = {
            "load_bias": 0, "stack_base": hx(STACK_BASE),
            "stack_size": STACK_SIZE, "stack_initial_sp": hx(STACK),
            "hook": hx(GL_HOOK), "object_fixture": hx(OBJECT),
            "pic_base_r4": hx(PIC_BASE),
        }
        specs = build_cases()
        records: list[dict[str, Any]] = []
        for spec in specs:
            records.append(run_case(raw, elf, spec))
        repeat_spec = specs[-1]
        repeated = run_case(raw, elf, repeat_spec)
        first_repeatable = next(r for r in records if r["case_id"] == repeat_spec["case_id"])
        repeat_equal = canonical_json(first_repeatable) == canonical_json(repeated)
        repeat_sha = (sha256(canonical_json(first_repeatable).encode()),
                      sha256(canonical_json(repeated).encode()))
        report["case_count"] = len(records)
        report["cases"] = records
        checks = derive_checks(specs, records, repeat_equal, repeat_sha)
        checks.append({"name": "pinned_ELF_symbol_edges_and_entry_span",
                       "passed": identity["target"]["va"] == hx(ENTRY) and
                                 identity["target"]["size"] == ENTRY_SIZE and
                                 len(identity["direct_internal_edges"]) == 2,
                       "target": identity["target"],
                       "direct_edges": identity["direct_internal_edges"]})
        checks.append({"name": "self_check_failure_maps_to_nonzero_exit",
                       "passed": exit_code_for(None, 1) == 1 and
                                 exit_code_for(None, 0) == 0 and
                                 exit_code_for("fatal", 0) == 1})
        report["self_checks"] = checks
        report["self_checks_passed"] = sum(bool(x["passed"]) for x in checks)
        report["self_checks_failed"] = sum(not bool(x["passed"]) for x in checks)
    except Exception as exc:
        report["fatal_error"] = f"{type(exc).__name__}: {exc}"
        report["self_checks"].append({"name": "execution_completed", "passed": False,
                                      "error": report["fatal_error"]})
        report["self_checks_failed"] = 1

    script_path = Path(__file__).resolve()
    report["script"] = {"path": str(script_path),
                         "sha256": sha256(script_path.read_bytes()) if script_path.exists() else None}
    payload = (canonical_json(report) + "\n").encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(payload)
    summary = {
        "out": str(out), "trace_sha256": sha256(payload),
        "total_cases": report["case_count"],
        "self_checks_passed": report["self_checks_passed"],
        "self_checks_failed": report["self_checks_failed"],
        "timeline_events": sum(len(x.get("timeline", [])) for x in report["cases"]),
        "fatal_error": report["fatal_error"],
    }
    print(canonical_json(summary))
    return exit_code_for(report["fatal_error"], report["self_checks_failed"])


if __name__ == "__main__":
    raise SystemExit(main())
