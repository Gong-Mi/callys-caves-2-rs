#!/data/data/com.termux/files/usr/bin/python3
"""Run the pinned ARMv7 SetSamplerState body directly in Unicorn.

This is an original-instruction observation arm. It only reads the pinned ELF,
uses synthetic table sentinels, and never imports or reads a translated C body.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import struct
from pathlib import Path
from typing import Any

import unicorn as ucmod
from elftools.elf.elffile import ELFFile
from unicorn import arm_const as arm

ORACLE = Path("/data/data/com.termux/files/home/cally-oracle/libyoyo.so")
PINNED_SHA256 = "3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a"
SYMBOL = "_ZN8Graphics15SetSamplerStateEi13eSamplerStatej"
FUNCTION = 0x1804B0
FUNCTION_SIZE = 260
PIC_BASE_R3 = 0x3F1C58
UPDATE_CURRENT_TEXTURE_SETTINGS = 0x180ED4
TAIL_BRANCH = 0x1804FC

TABLES = (
    ("g_TextureFilterMag", 0x3F286C),
    ("g_TextureFilterMin", 0x3F284C),
    ("g_TextureWrapModeU", 0x3F280C),
    ("g_TextureWrapModeV", 0x3F27EC),
    ("g_TextureFilterMip", 0x3F282C),
    ("g_TextureMinMip", 0x4A23D0),
    ("g_TextureMaxMip", 0x3F27CC),
    ("g_TextureMipBias", 0x4A23B0),
    ("g_TextureMaxAniso", 0x3F27AC),
)

PAGE = 0x1000
STOP = 0x02000000
STACK = 0x02100800
STACK_BASE = 0x02100000
STACK_SIZE = 3 * PAGE
STACK_FILL = 0xCD
U32_MASK = 0xFFFFFFFF
VALID_STAGES = (0, 1, 3, 7)
BOUNDARY_STAGES = (8,)
INVALID_STAGES = (9, 0x80000000, 0xFFFFFFFF)
INVALID_STATES = (9, 10, 0x80000000, 0xFFFFFFFF)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def u32(value: int) -> int:
    return value & U32_MASK


def hx(value: int) -> str:
    return f"0x{u32(value):08x}"


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def va_file_offset(elf: ELFFile, va: int, size: int = 4) -> int:
    for seg in elf.iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        start = int(seg["p_vaddr"])
        end = start + int(seg["p_filesz"])
        if start <= va and va + size <= end:
            return int(seg["p_offset"]) + va - start
    raise ValueError(f"VA 0x{va:x} is not file-backed")


def file_word(raw: bytes, elf: ELFFile, va: int) -> int:
    return struct.unpack_from("<I", raw, va_file_offset(elf, va, 4))[0]


def segment_for_va(elf: ELFFile, va: int, size: int, *, executable: bool = False,
                   writable: bool = False) -> Any:
    for seg in elf.iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        start = int(seg["p_vaddr"])
        end = start + int(seg["p_memsz"])
        flags = int(seg["p_flags"])
        if start <= va and va + size <= end:
            if executable and not (flags & 1):  # PF_X
                continue
            if writable and not (flags & 2):  # PF_W
                continue
            return seg
    purpose = " executable" if executable else ""
    if writable:
        purpose += " writable"
    raise ValueError(f"VA 0x{va:x}+0x{size:x} is not in a PT_LOAD{purpose} span")


def pin_elf(raw: bytes) -> ELFFile:
    digest = sha256(raw)
    require(digest == PINNED_SHA256, f"pinned ELF SHA-256 mismatch: {digest}")
    elf = ELFFile(io.BytesIO(raw))
    require(elf.elfclass == 32, "expected ELF32")
    require(elf.header["e_machine"] == "EM_ARM", "expected EM_ARM")
    require(elf.little_endian, "expected little-endian ELF")
    require(elf.header["e_type"] == "ET_DYN", "expected ET_DYN image")
    dynsym = elf.get_section_by_name(".dynsym")
    require(dynsym is not None, "missing .dynsym")
    symbols = dynsym.get_symbol_by_name(SYMBOL) or []
    require(len(symbols) == 1, f"target symbol count: {len(symbols)}")
    symbol = symbols[0]
    require(int(symbol["st_value"]) == FUNCTION, "target symbol VA mismatch")
    require(int(symbol["st_size"]) == FUNCTION_SIZE, "target symbol size mismatch")
    require(symbol["st_info"]["type"] == "STT_FUNC", "target is not STT_FUNC")
    require((int(symbol["st_value"]) & 1) == 0, "target symbol is not ARM-state aligned")
    segment_for_va(elf, FUNCTION, FUNCTION_SIZE, executable=True)
    segment_for_va(elf, UPDATE_CURRENT_TEXTURE_SETTINGS, 4, executable=True)
    segment_for_va(elf, PIC_BASE_R3, 4)

    ranges = []
    for name, va in TABLES:
        symbols = dynsym.get_symbol_by_name(name) or []
        require(len(symbols) == 1, f"table symbol count for {name}: {len(symbols)}")
        table_symbol = symbols[0]
        require(int(table_symbol["st_value"]) == va, f"table VA mismatch for {name}")
        require(int(table_symbol["st_size"]) == 32, f"table size mismatch for {name}")
        require(table_symbol["st_info"]["type"] == "STT_OBJECT", f"not an object symbol: {name}")
        segment_for_va(elf, va, 8 * 4, writable=True)
        ranges.append((va, va + 8 * 4, name))
    for i, (lo, hi, name) in enumerate(ranges):
        for other_lo, other_hi, other_name in ranges[i + 1:]:
            require(hi <= other_lo or other_hi <= lo,
                    f"overlapping table spans: {name} / {other_name}")

    # Verify the declared internal tail-branch directly from the pinned bytes.
    branch = file_word(raw, elf, TAIL_BRANCH)
    require((branch >> 28) == 0xE and ((branch >> 25) & 0x7) == 0x5,
            f"0x{TAIL_BRANCH:x} is not an unconditional ARM B")
    imm24 = branch & 0x00FFFFFF
    if imm24 & 0x00800000:
        imm24 -= 0x01000000
    branch_target = u32(TAIL_BRANCH + 8 + (imm24 << 2))
    require(branch_target == UPDATE_CURRENT_TEXTURE_SETTINGS,
            f"tail branch target mismatch: 0x{branch_target:x}")
    return elf


def reserve(vm: ucmod.Uc, mapped: set[int], va: int, size: int) -> None:
    first = va & ~(PAGE - 1)
    end = (va + size + PAGE - 1) & ~(PAGE - 1)
    for page in range(first, end, PAGE):
        if page not in mapped:
            vm.mem_map(page, PAGE)
            mapped.add(page)


def load_image(raw: bytes, elf: ELFFile) -> tuple[ucmod.Uc, dict[str, Any], list[tuple[int, bytes]]]:
    vm = ucmod.Uc(ucmod.UC_ARCH_ARM, ucmod.UC_MODE_ARM)
    vm.ctl_set_cpu_model(arm.UC_CPU_ARM_CORTEX_A15)
    vm.reg_write(arm.UC_ARM_REG_C1_C0_2, 0x00F00000)
    vm.reg_write(arm.UC_ARM_REG_FPEXC, 0x40000000)

    mapped: set[int] = set()
    segments: list[dict[str, int]] = []
    for seg in elf.iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        va = int(seg["p_vaddr"])
        filesz = int(seg["p_filesz"])
        memsz = int(seg["p_memsz"])
        reserve(vm, mapped, va, memsz)
        if filesz:
            vm.mem_write(va, seg.data())
        if memsz > filesz:
            vm.mem_write(va + filesz, bytes(memsz - filesz))
        segments.append({"va": va, "filesz": filesz, "memsz": memsz,
                         "flags": int(seg["p_flags"])})

    # The image runs at its link-time VAs (load bias 0); apply in-image RELATIVE
    # relocations so all executed pointer-bearing slots match the loaded image.
    relative_relocations = 0
    for section in elf.iter_sections():
        if section.header["sh_type"] not in ("SHT_REL", "SHT_RELA"):
            continue
        for relocation in section.iter_relocations():
            if int(relocation["r_info_type"]) != 23:  # R_ARM_RELATIVE
                continue
            target = int(relocation["r_offset"])
            if "r_addend" in relocation.entry:
                addend = int(relocation.entry["r_addend"])
            else:
                addend = struct.unpack("<I", vm.mem_read(target, 4))[0]
            vm.mem_write(target, struct.pack("<I", u32(addend)))
            relative_relocations += 1

    for va, size in ((STOP, PAGE), (STACK_BASE, STACK_SIZE)):
        reserve(vm, mapped, va, size)
    for name, va in TABLES:
        segment_for_va(elf, va, 8 * 4, writable=True)

    # Snapshot every loadable segment after BSS zero-fill and relocation, so the
    # repeat run starts from the same native image rather than prior writes.
    baseline = [(s["va"], bytes(vm.mem_read(s["va"], s["memsz"]))) for s in segments]
    mapping = {
        "load_bias": 0,
        "segments": segments,
        "relative_relocations_applied": relative_relocations,
        "mapped_pages": len(mapped),
        "stack": {"base": hx(STACK_BASE), "size": STACK_SIZE, "initial_sp": hx(STACK)},
        "sentinel": hx(STOP),
    }
    return vm, mapping, baseline


def sentinel_words(table_index: int) -> list[int]:
    # Disjoint, per-table/per-slot patterns; all differ from enumerated input values.
    return [u32(0xA5000000 + table_index * 0x00100000 + slot * 0x00010001)
            for slot in range(8)]


def write_words(vm: ucmod.Uc, va: int, values: list[int]) -> None:
    vm.mem_write(va, struct.pack("<" + "I" * len(values), *(u32(x) for x in values)))


def read_words(vm: ucmod.Uc, va: int, count: int = 8) -> list[int]:
    return list(struct.unpack("<" + "I" * count, vm.mem_read(va, count * 4)))


def reset_and_seed(vm: ucmod.Uc, baseline: list[tuple[int, bytes]], spec: dict[str, Any]) -> dict[str, list[int]]:
    for va, data in baseline:
        vm.mem_write(va, data)
    vm.mem_write(STACK_BASE, bytes([STACK_FILL]) * STACK_SIZE)

    before: dict[str, list[int]] = {}
    for index, (name, va) in enumerate(TABLES):
        words = sentinel_words(index)
        write_words(vm, va, words)
        before[name] = words

    for index in range(13):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{index}"), 0)
    vm.reg_write(arm.UC_ARM_REG_R0, u32(spec["stage"]))
    vm.reg_write(arm.UC_ARM_REG_R1, u32(spec["state"]))
    vm.reg_write(arm.UC_ARM_REG_R2, u32(spec["value"]))
    vm.reg_write(arm.UC_ARM_REG_R3, PIC_BASE_R3)
    vm.reg_write(arm.UC_ARM_REG_SP, STACK)
    vm.reg_write(arm.UC_ARM_REG_LR, STOP)
    vm.reg_write(arm.UC_ARM_REG_FPSCR, 0)
    vm.reg_write(arm.UC_ARM_REG_FPEXC, 0x40000000)
    for index in range(32):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_D{index}"), 0)
    return before


def table_differences(before: dict[str, list[int]], after: dict[str, list[int]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    table_va = dict(TABLES)
    for name, _ in TABLES:
        diffs = []
        for slot, (old, new) in enumerate(zip(before[name], after[name])):
            if old != new:
                diffs.append({
                    "slot_index": slot,
                    "slot_offset_bytes": slot * 4,
                    "address": hx(table_va[name] + slot * 4),
                    "before": hx(old),
                    "after": hx(new),
                })
        result[name] = {
            "va": hx(table_va[name]),
            "slot_count": 8,
            "before": [hx(value) for value in before[name]],
            "after": [hx(value) for value in after[name]],
            "diffs": diffs,
        }
    return result


def run_once(vm: ucmod.Uc, baseline: list[tuple[int, bytes]],
             image_ranges: list[tuple[int, int]], spec: dict[str, Any]) -> dict[str, Any]:
    before = reset_and_seed(vm, baseline, spec)
    table_writes: list[dict[str, Any]] = []
    other_image_writes: list[dict[str, Any]] = []
    update_events: list[dict[str, Any]] = []

    def on_write(cpu: ucmod.Uc, access: int, address: int, size: int,
                 value: int, user_data: Any) -> None:
        write_end = address + size
        matched_table = False
        for name, va in TABLES:
            table_end = va + 32
            if address >= table_end or va >= write_end:
                continue
            matched_table = True
            touched = []
            for slot in range(8):
                slot_lo = va + slot * 4
                slot_hi = slot_lo + 4
                if address < slot_hi and slot_lo < write_end:
                    touched.append(slot)
            mask = (1 << (size * 8)) - 1
            raw_value = value & mask
            try:
                write_bytes = raw_value.to_bytes(size, "little", signed=False)
            except OverflowError:
                write_bytes = b""
            table_writes.append({
                "seq": len(table_writes) + 1,
                "pc": hx(cpu.reg_read(arm.UC_ARM_REG_PC)),
                "table": name,
                "table_va": hx(va),
                "address": hx(address),
                "slot_offset_bytes": address - va,
                "slot_index": (address - va) // 4,
                "slot_aligned": (address - va) % 4 == 0,
                "size": size,
                "slots_touched": touched,
                "written_value_u32": hx(raw_value) if size == 4 else None,
                "written_value_raw": f"0x{raw_value:x}",
                "write_bytes_le": write_bytes.hex(),
            })
        if not matched_table and any(lo < write_end and address < hi for lo, hi in image_ranges):
            mask = (1 << (size * 8)) - 1
            raw_value = value & mask
            try:
                write_bytes = raw_value.to_bytes(size, "little", signed=False)
            except OverflowError:
                write_bytes = b""
            other_image_writes.append({
                "seq": len(other_image_writes) + 1,
                "pc": hx(cpu.reg_read(arm.UC_ARM_REG_PC)),
                "address": hx(address),
                "size": size,
                "written_value_raw": f"0x{raw_value:x}",
                "write_bytes_le": write_bytes.hex(),
            })

    def on_update_entry(cpu: ucmod.Uc, pc: int, size: int, user_data: Any) -> None:
        lr = cpu.reg_read(arm.UC_ARM_REG_LR)
        update_events.append({
            "seq": len(update_events) + 1,
            "pc": hx(pc),
            "r0_stage": hx(cpu.reg_read(arm.UC_ARM_REG_R0)),
            "lr": hx(lr),
            "action": "captured_and_returned_at_entry; update body not executed",
        })
        # This is the selected boundary: record the real tail-call argument, then
        # return directly to the outer sentinel without executing UpdateCurrentTextureSettings.
        cpu.reg_write(arm.UC_ARM_REG_PC, lr)

    write_hook = vm.hook_add(ucmod.UC_HOOK_MEM_WRITE, on_write)
    update_hook = vm.hook_add(ucmod.UC_HOOK_CODE, on_update_entry,
                              begin=UPDATE_CURRENT_TEXTURE_SETTINGS,
                              end=UPDATE_CURRENT_TEXTURE_SETTINGS)
    uc_error = None
    try:
        try:
            vm.emu_start(FUNCTION, STOP, count=10000)
        except ucmod.UcError as exc:
            uc_error = str(exc)
    finally:
        vm.hook_del(update_hook)
        vm.hook_del(write_hook)

    final_pc = vm.reg_read(arm.UC_ARM_REG_PC)
    final_sp = vm.reg_read(arm.UC_ARM_REG_SP)
    after = {name: read_words(vm, va) for name, va in TABLES}
    return {
        "case_id": spec["case_id"],
        "category": spec["category"],
        "input": {
            "stage_r0": hx(spec["stage"]),
            "state_r1": hx(spec["state"]),
            "value_r2": hx(spec["value"]),
            "pic_base_r3": hx(PIC_BASE_R3),
        },
        "tables": table_differences(before, after),
        "table_writes": table_writes,
        "other_image_writes": other_image_writes,
        "update_current_texture_settings_entries": update_events,
        "return": {
            "pc": hx(final_pc),
            "sp": hx(final_sp),
            "normal_return": uc_error is None and final_pc == STOP,
        },
        "execution": {
            "stop_reason": "guest_error" if uc_error else ("sentinel" if final_pc == STOP else "instruction_budget_or_other_stop"),
            "uc_error": uc_error,
        },
    }


def make_specs() -> list[dict[str, Any]]:
    values = [0x7FC00000, 0x80000000, 0xFFFFFFFF]
    index = len(values)
    while len(values) < (9 * len(VALID_STAGES) + len(INVALID_STATES) + len(INVALID_STAGES)
                         + 9 * len(BOUNDARY_STAGES)):
        candidate = u32(0x13579BDF + index * 0x01010101)
        if candidate not in values:
            values.append(candidate)
        index += 1
    specs: list[dict[str, Any]] = []
    ordinal = 0
    for state in range(9):
        for stage in VALID_STAGES:
            specs.append({"case_id": f"enum:{state}:stage:{stage}",
                          "category": "valid_enum", "stage": stage,
                          "state": state, "value": values[ordinal]})
            ordinal += 1
    for state in INVALID_STATES:
        specs.append({"case_id": f"default-state:{hx(state)}",
                      "category": "default_state", "stage": 3,
                      "state": state, "value": values[ordinal]})
        ordinal += 1
    for stage in INVALID_STAGES:
        specs.append({"case_id": f"invalid-stage:{hx(stage)}",
                      "category": "invalid_stage", "stage": stage,
                      "state": 0, "value": values[ordinal]})
        ordinal += 1
    for stage in BOUNDARY_STAGES:
        for state in range(9):
            specs.append({"case_id": f"boundary-stage8:state:{state}",
                          "category": "boundary_stage_8", "stage": stage,
                          "state": state, "value": values[ordinal]})
            ordinal += 1
    require(len(specs) == 52, f"unexpected case count: {len(specs)}")
    require(len({spec["value"] for spec in specs}) == len(specs), "case values are not unique")
    require({0x7FC00000, 0x80000000, 0xFFFFFFFF}.issubset({s["value"] for s in specs}),
            "required u32 bit patterns missing")
    return specs


def pair_case(vm: ucmod.Uc, baseline: list[tuple[int, bytes]],
              image_ranges: list[tuple[int, int]], spec: dict[str, Any]) -> dict[str, Any]:
    first = run_once(vm, baseline, image_ranges, spec)
    repeated = run_once(vm, baseline, image_ranges, spec)
    first_digest = sha256(canonical_json(first).encode())
    repeated_digest = sha256(canonical_json(repeated).encode())
    return {
        **first,
        "repeatability": {
            "same_input_trace_identical": canonical_json(first) == canonical_json(repeated),
            "first_trace_sha256": first_digest,
            "repeat_trace_sha256": repeated_digest,
        },
    }


def get_diffs(case: dict[str, Any]) -> list[dict[str, Any]]:
    return [diff for table in case["tables"].values() for diff in table["diffs"]]


def check_cases(specs: list[dict[str, Any]], cases: list[dict[str, Any]], checks: list[dict[str, Any]]) -> None:
    require(len(specs) == len(cases), "spec/case population mismatch")
    by_id = {case["case_id"]: case for case in cases}
    require(len(by_id) == len(cases), "duplicate case IDs")

    valid_specs = [s for s in specs if s["category"] == "valid_enum"]
    valid_cases = [by_id[s["case_id"]] for s in valid_specs]
    valid_pairs = {(s["state"], s["stage"]) for s in valid_specs}
    checks.append({
        "name": "valid_state_stage_cartesian_product",
        "passed": len(valid_specs) == 36 and valid_pairs ==
            {(state, stage) for state in range(9) for stage in VALID_STAGES},
        "cases": len(valid_specs),
        "expected_cases": 36,
    })

    default_specs = [s for s in specs if s["category"] == "default_state"]
    default_cases = [by_id[s["case_id"]] for s in default_specs]
    checks.append({
        "name": "invalid_state_default_branch_inputs",
        "passed": {s["state"] for s in default_specs} == set(INVALID_STATES) and
            len(default_specs) == 4,
        "cases": len(default_specs),
        "states": [hx(s["state"]) for s in default_specs],
    })

    invalid_specs = [s for s in specs if s["category"] == "invalid_stage"]
    invalid_cases = [by_id[s["case_id"]] for s in invalid_specs]
    checks.append({
        "name": "invalid_stage_guard_inputs",
        "passed": {s["stage"] for s in invalid_specs} == set(INVALID_STAGES) and
            len(invalid_specs) == 3,
        "cases": len(invalid_specs),
        "stages": [hx(s["stage"]) for s in invalid_specs],
    })

    boundary_cases = [c for c in cases if c["category"] == "boundary_stage_8"]
    boundary_details = []
    boundary_ok = len(boundary_cases) == 9
    for case in boundary_cases:
        state = int(case["input"]["state_r1"], 16)
        expected_addr = hx(TABLES[state][1] + 32)
        # Seven tables' +0x20 lands on the next table's [0] (captured as a
        # table_write); Mag+0x20 (g_ColourWriteEnable) and MinMip+0x20 (g_CullMode)
        # land outside all tables (captured as other_image_writes).
        writes = [{k: e[k] for k in ("address", "size", "written_value_raw")}
                  for e in (*case["table_writes"], *case["other_image_writes"])]
        tails = case["update_current_texture_settings_entries"]
        ok = (len(writes) == 1 and
              writes[0]["address"] == expected_addr and writes[0]["size"] == 4 and
              writes[0]["written_value_raw"] == case["input"]["value_r2"] and
              len(tails) == 1 and tails[0]["r0_stage"] == "0x00000008")
        boundary_ok = boundary_ok and ok
        boundary_details.append({"case_id": case["case_id"], "expected_addr": expected_addr,
                                 "writes": writes, "tail_count": len(tails), "ok": ok})
    checks.append({
        "name": "stage_8_bxhi_admits_adjacent_word_store_and_tailcall",
        "passed": boundary_ok,
        "cases": len(boundary_cases),
        "details": boundary_details,
    })

    valid_tail_ok = all(
        len(case["update_current_texture_settings_entries"]) == 1 and
        case["update_current_texture_settings_entries"][0]["r0_stage"] == case["input"]["stage_r0"]
        for case in valid_cases)
    checks.append({
        "name": "valid_cases_tailcall_once_with_stage_in_r0",
        "passed": valid_tail_ok,
        "cases": len(valid_cases),
        "tail_entries": sum(len(c["update_current_texture_settings_entries"]) for c in valid_cases),
    })

    valid_write_ok = True
    observed_table_for_state: dict[int, str] = {}
    for spec, case in zip(valid_specs, valid_cases):
        events = case["table_writes"]
        if len(events) != 1:
            valid_write_ok = False
            continue
        event = events[0]
        if (event["size"] != 4 or not event["slot_aligned"] or
                event["slot_index"] != spec["stage"] or
                event["slot_offset_bytes"] != spec["stage"] * 4 or
                event["written_value_u32"] != hx(spec["value"])):
            valid_write_ok = False
        previous = observed_table_for_state.setdefault(spec["state"], event["table"])
        if previous != event["table"]:
            valid_write_ok = False
    checks.append({
        "name": "valid_state_writes_use_stage_slot_and_input_u32",
        "passed": valid_write_ok,
        "cases": len(valid_cases),
        "table_for_each_state": {hx(k): v for k, v in sorted(observed_table_for_state.items())},
    })
    checks.append({
        "name": "nine_valid_states_select_nine_distinct_tables",
        "passed": set(observed_table_for_state) == set(range(9)) and
            set(observed_table_for_state.values()) == {name for name, _ in TABLES} and
            len(set(observed_table_for_state.values())) == 9,
        "states": len(observed_table_for_state),
        "distinct_tables": len(set(observed_table_for_state.values())),
    })

    default_no_writes = all(not case["table_writes"] and not get_diffs(case) for case in default_cases)
    default_tail_ok = all(
        len(case["update_current_texture_settings_entries"]) == 1 and
        case["update_current_texture_settings_entries"][0]["r0_stage"] == case["input"]["stage_r0"]
        for case in default_cases)
    checks.append({
        "name": "invalid_state_default_has_no_table_write_and_still_tailcalls",
        "passed": default_no_writes and default_tail_ok,
        "cases": len(default_cases),
        "table_write_events": sum(len(c["table_writes"]) for c in default_cases),
        "tail_entries": sum(len(c["update_current_texture_settings_entries"]) for c in default_cases),
    })

    invalid_no_writes = all(not case["table_writes"] and not get_diffs(case) for case in invalid_cases)
    invalid_no_tail = all(not case["update_current_texture_settings_entries"] for case in invalid_cases)
    checks.append({
        "name": "invalid_stage_has_no_table_write",
        "passed": invalid_no_writes,
        "cases": len(invalid_cases),
        "table_write_events": sum(len(c["table_writes"]) for c in invalid_cases),
        "other_image_write_events": sum(len(c["other_image_writes"]) for c in invalid_cases),
    })
    invalid_no_other_image_writes = all(not case["other_image_writes"] for case in invalid_cases)
    checks.append({
        "name": "invalid_stage_has_no_out_of_table_image_write",
        "passed": invalid_no_other_image_writes,
        "cases": len(invalid_cases),
        "writes": [{"case_id": case["case_id"], **event}
                   for case in invalid_cases for event in case["other_image_writes"]],
    })
    checks.append({
        "name": "invalid_stage_has_no_tailcall",
        "passed": invalid_no_tail,
        "cases": len(invalid_cases),
        "tail_entries": sum(len(c["update_current_texture_settings_entries"]) for c in invalid_cases),
        "violating_cases": [c["case_id"] for c in invalid_cases
                            if c["update_current_texture_settings_entries"]],
    })

    return_ok = all(c["return"]["normal_return"] and c["return"]["pc"] == hx(STOP) and
                    c["return"]["sp"] == hx(STACK) for c in cases)
    checks.append({
        "name": "all_runs_returned_to_sentinel_with_balanced_stack",
        "passed": return_ok,
        "cases": len(cases),
        "bad_cases": [c["case_id"] for c in cases if not c["return"]["normal_return"] or
                       c["return"]["pc"] != hx(STOP) or c["return"]["sp"] != hx(STACK)],
    })

    repeat_ok = all(c["repeatability"]["same_input_trace_identical"] and
                    c["repeatability"]["first_trace_sha256"] == c["repeatability"]["repeat_trace_sha256"]
                    for c in cases)
    checks.append({
        "name": "every_same_input_repeat_has_identical_trace",
        "passed": repeat_ok,
        "cases": len(cases),
        "mismatches": [c["case_id"] for c in cases if not c["repeatability"]["same_input_trace_identical"]],
    })

    table_shape_ok = True
    write_consistency_ok = True
    consistency_errors = []
    for case in cases:
        for name, va in TABLES:
            row = case["tables"][name]
            if row["va"] != hx(va) or row["slot_count"] != 8 or len(row["before"]) != 8 or len(row["after"]) != 8:
                table_shape_ok = False
        writes_by_slot: dict[tuple[str, int], list[dict[str, Any]]] = {}
        for event in case["table_writes"]:
            name = event["table"]
            if name not in dict(TABLES) or event["table_va"] != hx(dict(TABLES)[name]):
                write_consistency_ok = False
                consistency_errors.append(f"{case['case_id']}:unknown table binding")
                continue
            for slot in event["slots_touched"]:
                writes_by_slot.setdefault((name, slot), []).append(event)
        for name, row in case["tables"].items():
            for diff in row["diffs"]:
                slot = diff["slot_index"]
                events = writes_by_slot.get((name, slot), [])
                if not events:
                    write_consistency_ok = False
                    consistency_errors.append(f"{case['case_id']}:{name}[{slot}] changed without write-hook event")
                elif events[-1]["size"] == 4 and events[-1]["slot_aligned"]:
                    if events[-1]["written_value_u32"] != diff["after"]:
                        write_consistency_ok = False
                        consistency_errors.append(f"{case['case_id']}:{name}[{slot}] final value mismatch")
    checks.append({
        "name": "nine_table_8_slot_snapshots_and_write_hook_reconcile",
        "passed": table_shape_ok and write_consistency_ok,
        "table_count_per_case": 9,
        "slots_per_table": 8,
        "errors": consistency_errors[:30],
    })

    update_entries = [event for case in cases for event in case["update_current_texture_settings_entries"]]
    update_ok = all(event["pc"] == hx(UPDATE_CURRENT_TEXTURE_SETTINGS) and event["lr"] == hx(STOP)
                    for event in update_entries)
    checks.append({
        "name": "update_entry_hook_pc_and_tail_lr",
        "passed": update_ok,
        "entries": len(update_entries),
        "bad_events": [e for e in update_entries if e["pc"] != hx(UPDATE_CURRENT_TEXTURE_SETTINGS) or
                       e["lr"] != hx(STOP)][:10],
    })


def summarize_observations(cases: list[dict[str, Any]]) -> dict[str, Any]:
    table_counts = {name: 0 for name, _ in TABLES}
    state_observations: dict[int, list[dict[str, Any]]] = {state: [] for state in range(9)}
    tail_entries = 0
    table_write_events = 0
    other_image_write_events = 0
    changed_slots = 0
    invalid_stage_observations = []
    for case in cases:
        tail_entries += len(case["update_current_texture_settings_entries"])
        table_write_events += len(case["table_writes"])
        other_image_write_events += len(case["other_image_writes"])
        changed_slots += len(get_diffs(case))
        if case["category"] == "invalid_stage":
            invalid_stage_observations.append({
                "stage": case["input"]["stage_r0"],
                "table_write_events": len(case["table_writes"]),
                "other_image_writes": case["other_image_writes"],
                "update_entries": case["update_current_texture_settings_entries"],
            })
        for event in case["table_writes"]:
            table_counts[event["table"]] += 1
        if case["category"] == "valid_enum":
            state = int(case["input"]["state_r1"], 16)
            state_observations[state].append({
                "case_id": case["case_id"],
                "stage": case["input"]["stage_r0"],
                "input_value": case["input"]["value_r2"],
                "writes": [{
                    "table": e["table"],
                    "table_va": e["table_va"],
                    "slot_index": e["slot_index"],
                    "slot_offset_bytes": e["slot_offset_bytes"],
                    "written_value_u32": e["written_value_u32"],
                    "size": e["size"],
                } for e in case["table_writes"]],
            })
    return {
        "tailcall_entries_total": tail_entries,
        "table_write_events_total": table_write_events,
        "other_image_write_events_total": other_image_write_events,
        "table_slots_changed_total": changed_slots,
        "write_events_by_table": table_counts,
        "invalid_stage_observations": invalid_stage_observations,
        "valid_state_observations": {hx(state): state_observations[state] for state in range(9)},
    }


def make_out_path(value: str | None) -> Path:
    scratch_value = os.environ.get("TMPDIR")
    if not scratch_value:
        raise ValueError("TMPDIR must be explicitly set to the allowed scratch directory")
    scratch = Path(scratch_value).expanduser().resolve()
    out = (Path(value).expanduser() if value else scratch / "wl72_sss_b_set_sampler_state_trace.json").resolve()
    try:
        out.relative_to(scratch)
    except ValueError as exc:
        raise ValueError(f"--out must be under TMPDIR ({scratch})") from exc
    require(out.name.startswith("wl72_sss_b_"), "--out basename must start with wl72_sss_b_")
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", help="JSON trace path under $TMPDIR/wl72_sss_b_*")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out_path = make_out_path(args.out)
    checks: list[dict[str, Any]] = []
    cases: list[dict[str, Any]] = []
    fatal_error = None
    raw: bytes | None = None
    elf: ELFFile | None = None
    mapping: dict[str, Any] = {}
    specs: list[dict[str, Any]] = []
    try:
        raw = ORACLE.read_bytes()
        elf = pin_elf(raw)
        vm, mapping, baseline = load_image(raw, elf)
        image_ranges = [(va, va + len(data)) for va, data in baseline]
        specs = make_specs()
        for spec in specs:
            cases.append(pair_case(vm, baseline, image_ranges, spec))
        check_cases(specs, cases, checks)
    except Exception as exc:
        fatal_error = f"{type(exc).__name__}: {exc}"
        checks.append({"name": "execution_completed", "passed": False, "error": fatal_error})

    failed = [check for check in checks if not check.get("passed", False)]
    report = {
        "schema": "set-sampler-state-oracle/v1",
        "evidence": "pinned ARMv7 original instructions executed directly under Unicorn; translated C files are not read or imported",
        "elf": str(ORACLE),
        "elf_sha256": sha256(raw) if raw is not None else None,
        "script": {"path": str(Path(__file__).resolve()),
                   "sha256": sha256(Path(__file__).read_bytes())},
        "symbol": {"name": SYMBOL, "va": hx(FUNCTION), "size": FUNCTION_SIZE},
        "pic_base_r3": hx(PIC_BASE_R3),
        "table_layout": [{"name": name, "va": hx(va), "symbol_size_bytes": 32,
                          "slot_count": 8, "slot_width_bytes": 4} for name, va in TABLES],
        "update_hook": {
            "entry_va": hx(UPDATE_CURRENT_TEXTURE_SETTINGS),
            "tail_branch_va": hx(TAIL_BRANCH),
            "strategy": "record R0 at entry and set PC=LR; UpdateCurrentTextureSettings body and GL function pointers are not executed",
        },
        "runtime": {
            "python": platform.python_version(),
            "unicorn": ucmod.__version__,
            "elftools": __import__("elftools").__version__,
            "architecture": "ARMv7 ARM state",
            "mapping": mapping,
        },
        "case_count": len(cases),
        "execution_count_including_repeats": len(cases) * 2,
        "self_checks": checks,
        "self_checks_passed": sum(1 for check in checks if check.get("passed", False)),
        "self_checks_failed": len(failed),
        "fatal_error": fatal_error,
        "observed_summary": summarize_observations(cases),
        "cases": cases,
    }
    payload = (canonical_json(report) + "\n").encode()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(payload)
    summary = {
        "out": str(out_path),
        "trace_sha256": sha256(payload),
        "total_cases": len(cases),
        "runs_including_repeats": len(cases) * 2,
        "self_checks_passed": report["self_checks_passed"],
        "self_checks_failed": report["self_checks_failed"],
        "failed_checks": [check["name"] for check in failed],
        "tailcall_entries": report["observed_summary"]["tailcall_entries_total"],
        "table_write_events": report["observed_summary"]["table_write_events_total"],
        "other_image_write_events": report["observed_summary"]["other_image_write_events_total"],
        "changed_table_slots": report["observed_summary"]["table_slots_changed_total"],
        "write_events_by_table": report["observed_summary"]["write_events_by_table"],
        "valid_state_observations": report["observed_summary"]["valid_state_observations"],
        "fatal_error": fatal_error,
    }
    print(canonical_json(summary))
    return 1 if failed or fatal_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
