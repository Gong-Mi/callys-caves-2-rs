#!/data/data/com.termux/files/usr/bin/python3
"""Bounded Unicorn observation of pinned ARMv7 RenderStateManager code.

All measurements in this file come from executing the hash-pinned ELF bytes.
The fixture objects and external Graphics entry hooks are synthetic boundaries;
the Graphics function bodies are intentionally skipped by returning through LR.
"""
from __future__ import annotations

import argparse
import hashlib
import io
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
EXPECTED_PYTHON = "/data/data/com.termux/files/usr/bin/python3"

SET_SAMPLER = 0x167EF4
SET_SAMPLER_SIZE = 0x98
FLUSH = 0x168134
FLUSH_SIZE = 0x160
GRAPHICS_SET_RENDER = 0x17FD24
GRAPHICS_SET_SAMPLER = 0x1804B0

STOP = 0x02000000
STACK = 0x02100800
OBJECT = 0x02400000
OBJECT_SIZE = 1024
PAGE = 0x1000
U32_MASK = 0xFFFFFFFF
U64_MASK = 0xFFFFFFFFFFFFFFFF

RENDER_DIRTY = 0x000
SAMPLER_DIRTY = 0x008
RENDER_COMMITTED = 0x010
SAMPLER_COMMITTED = 0x0A0
RENDER_CURRENT = 0x1E0
SAMPLER_CURRENT = 0x270
TOTAL_DIRTY = 0x3B0

SETTER_STAGES = (0, 1, 6, 7, 8)
SETTER_STATES = (0, 3, 8, 9)
SETTER_EXTRA_PAIRS = ((3, 1), (3, 2), (6, 4))
SETTER_COMPARISONS = (
    "current_eq_committed_eq",
    "current_eq_committed_ne",
    "current_ne_committed_eq",
    "current_ne_committed_ne",
)
RENDER_PROBE_BITS = (0, 1, 31, 32, 35)
SAMPLER_PROBE_BITS = (0, 1, 31, 32, 63)

SYMBOL_PINS = {
    "_ZN18RenderStateManager15SetSamplerStateEi13eSamplerStatej":
        (SET_SAMPLER, SET_SAMPLER_SIZE),
    "_ZN18RenderStateManager5FlushEv": (FLUSH, FLUSH_SIZE),
    "_ZN8Graphics14SetRenderStateE12eRenderStatej": (GRAPHICS_SET_RENDER, None),
    "_ZN8Graphics15SetSamplerStateEi13eSamplerStatej": (GRAPHICS_SET_SAMPLER, None),
}


def require(condition: bool, label: str) -> None:
    if not condition:
        raise RuntimeError(label)


def u32(value: int) -> int:
    return value & U32_MASK


def u64(value: int) -> int:
    return value & U64_MASK


def hx32(value: int) -> str:
    return f"0x{u32(value):08x}"


def hx64(value: int) -> str:
    return f"0x{u64(value):016x}"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def va_file_offset(elf: ELFFile, va: int, size: int = 4) -> int:
    for seg in elf.iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        lo = int(seg["p_vaddr"])
        hi = lo + int(seg["p_filesz"])
        if lo <= va and va + size <= hi:
            return int(seg["p_offset"]) + va - lo
    raise ValueError(f"VA {va:#x} is not file-backed")


def pin_elf(raw: bytes) -> ELFFile:
    digest = sha256(raw)
    require(digest == PINNED_SHA256, f"pinned ELF SHA-256 mismatch: {digest}")
    elf = ELFFile(io.BytesIO(raw))
    require(elf.elfclass == 32, "expected ELF32")
    require(elf.header["e_machine"] == "EM_ARM", "expected EM_ARM")
    require(elf.little_endian, "expected little-endian ELF")
    dynsym = elf.get_section_by_name(".dynsym")
    require(dynsym is not None, "missing .dynsym")
    pins: dict[str, dict[str, Any]] = {}
    for name, (expected_va, expected_size) in SYMBOL_PINS.items():
        found = dynsym.get_symbol_by_name(name) or []
        require(len(found) == 1, f"symbol count mismatch for {name}: {len(found)}")
        symbol = found[0]
        actual = int(symbol["st_value"])
        actual_size = int(symbol["st_size"])
        require(actual == expected_va, f"symbol VA mismatch for {name}: {actual:#x}")
        if expected_size is not None:
            require(actual_size == expected_size,
                    f"symbol size mismatch for {name}: {actual_size:#x}")
        pins[name] = {"va": hx32(actual), "size": actual_size,
                      "binding": symbol["st_info"]["bind"]}
    # Assert that both instruction windows are file-backed in this same pinned byte image.
    va_file_offset(elf, SET_SAMPLER, SET_SAMPLER_SIZE)
    va_file_offset(elf, FLUSH, FLUSH_SIZE)
    return elf


def reserve(vm: ucmod.Uc, mapped: set[int], va: int, size: int) -> None:
    first = va & ~(PAGE - 1)
    end = (va + size + PAGE - 1) & ~(PAGE - 1)
    for page in range(first, end, PAGE):
        if page not in mapped:
            vm.mem_map(page, PAGE)
            mapped.add(page)


def load_image(raw: bytes, elf: ELFFile) -> tuple[ucmod.Uc, dict[str, Any]]:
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
        vm.mem_write(va, seg.data())
        if memsz > filesz:
            vm.mem_write(va + filesz, bytes(memsz - filesz))
        segments.append({"va": va, "filesz": filesz, "memsz": memsz})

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

    fixed_pages = {STOP & ~(PAGE - 1), OBJECT & ~(PAGE - 1),
                   (STACK - PAGE) & ~(PAGE - 1)}
    require(not (fixed_pages & mapped), "fixture address overlaps a PT_LOAD page")
    reserve(vm, mapped, STOP, PAGE)
    reserve(vm, mapped, OBJECT, OBJECT_SIZE)
    reserve(vm, mapped, STACK - PAGE, PAGE * 3)
    return vm, {"segments": segments, "relative_relocations": relative_relocations,
                "load_bias": 0, "mapped_pages": len(mapped)}


def read_u32(vm: ucmod.Uc, address: int) -> int:
    return struct.unpack("<I", vm.mem_read(address, 4))[0]


def read_u64(vm: ucmod.Uc, address: int) -> int:
    return struct.unpack("<Q", vm.mem_read(address, 8))[0]


def write_u32(vm: ucmod.Uc, address: int, value: int) -> None:
    vm.mem_write(address, struct.pack("<I", u32(value)))


def write_u64(vm: ucmod.Uc, address: int, value: int) -> None:
    vm.mem_write(address, struct.pack("<Q", u64(value)))


def object_seed(vm: ucmod.Uc) -> None:
    # Word-index-coded sentinels make adjacent/unrelated fields distinguishable.
    words = [u32(0xC1000000 | ((index * 0x45D9F3B) & 0x00FFFFFF))
             for index in range(OBJECT_SIZE // 4)]
    vm.mem_write(OBJECT, struct.pack("<" + "I" * len(words), *words))


def reset_registers(vm: ucmod.Uc) -> None:
    for index in range(13):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{index}"), 0)
    vm.reg_write(arm.UC_ARM_REG_CPSR, 0x10)  # ARM state, user mode, clear condition flags.
    vm.reg_write(arm.UC_ARM_REG_SP, STACK)
    vm.reg_write(arm.UC_ARM_REG_LR, STOP)
    vm.mem_write(STACK - PAGE, bytes(PAGE * 2))


def reg_snapshot(vm: ucmod.Uc) -> tuple[int, ...]:
    values = [vm.reg_read(getattr(arm, f"UC_ARM_REG_R{index}")) for index in range(13)]
    values.extend((vm.reg_read(arm.UC_ARM_REG_SP), vm.reg_read(arm.UC_ARM_REG_LR),
                   vm.reg_read(arm.UC_ARM_REG_CPSR)))
    return tuple(values)


def field_labels(relative_address: int, size: int) -> list[str]:
    lo = relative_address
    hi = relative_address + size
    labels: list[str] = []
    fixed = ((RENDER_DIRTY, 8, "render_dirty"),
             (SAMPLER_DIRTY, 8, "sampler_dirty"),
             (TOTAL_DIRTY, 8, "total_dirty"))
    for start, length, name in fixed:
        if lo < start + length and start < hi:
            labels.append(name)
    arrays = ((RENDER_COMMITTED, 36, "render_committed"),
              (SAMPLER_COMMITTED, 90, "sampler_committed"),
              (RENDER_CURRENT, 36, "render_current"),
              (SAMPLER_CURRENT, 90, "sampler_current"))
    for start, count, name in arrays:
        end = start + count * 4
        if lo < end and start < hi:
            first = max(0, (lo - start) // 4)
            last = min(count - 1, (hi - 1 - start) // 4)
            if first == last:
                labels.append(f"{name}[{first}]")
            else:
                labels.append(f"{name}[{first}..{last}]")
    return labels


def append_event(state: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    event["seq"] = len(state["event_stream"]) + 1
    state["event_stream"].append(event)
    return event


def overlap_object(address: int, size: int) -> bool:
    return address < OBJECT + OBJECT_SIZE and OBJECT < address + size


def field_snapshot(vm: ucmod.Uc, index: int | None = None,
                   sampler: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {
        "render_dirty": hx64(read_u64(vm, OBJECT + RENDER_DIRTY)),
        "sampler_dirty": hx64(read_u64(vm, OBJECT + SAMPLER_DIRTY)),
        "total_dirty": hx64(read_u64(vm, OBJECT + TOTAL_DIRTY)),
    }
    if index is not None:
        if sampler:
            result["sampler_current"] = hx32(read_u32(vm, OBJECT + SAMPLER_CURRENT + index * 4))
            result["sampler_committed"] = hx32(read_u32(vm, OBJECT + SAMPLER_COMMITTED + index * 4))
        else:
            result["render_current"] = hx32(read_u32(vm, OBJECT + RENDER_CURRENT + index * 4))
            result["render_committed"] = hx32(read_u32(vm, OBJECT + RENDER_COMMITTED + index * 4))
        result["index"] = index
    return result


def external_snapshot(vm: ucmod.Uc, function: str, arg0: int, arg1: int,
                      value: int | None) -> dict[str, Any]:
    snap: dict[str, Any] = {
        "owner_self": hx32(OBJECT),
        "render_dirty": hx64(read_u64(vm, OBJECT + RENDER_DIRTY)),
        "sampler_dirty": hx64(read_u64(vm, OBJECT + SAMPLER_DIRTY)),
        "total_dirty": hx64(read_u64(vm, OBJECT + TOTAL_DIRTY)),
    }
    if function == "Graphics::SetRenderState":
        snap["render_state"] = field_snapshot(vm, arg0, sampler=False)
    elif function == "Graphics::SetSamplerState":
        slot = arg0 * 10 + arg1
        snap["slot"] = slot
        if 0 <= slot < 80:
            snap["sampler_state"] = field_snapshot(vm, slot, sampler=True)
    return snap


def install_case_hooks(vm: ucmod.Uc, function: str) -> tuple[dict[str, Any], list[Any]]:
    state: dict[str, Any] = {"event_stream": [], "reads": [], "writes": [],
                             "calls": [], "scans": [], "register_mismatches": 0}
    handles: list[Any] = []

    def memory_hook(cpu: ucmod.Uc, access: int, address: int, size: int,
                    value: int, _user_data: Any) -> None:
        if not overlap_object(address, size):
            return
        before = bytes(cpu.mem_read(address, size))
        relative = address - OBJECT
        if access == ucmod.UC_MEM_READ:
            event = append_event(state, {
                "kind": "memory_read", "address": hx32(address),
                "relative_address": f"+0x{relative:x}", "size": size,
                "value_hex": before.hex(), "fields": field_labels(relative, size),
            })
            state["reads"].append(event)
        elif access == ucmod.UC_MEM_WRITE:
            width_mask = (1 << (size * 8)) - 1
            stored = value & width_mask
            new_bytes = stored.to_bytes(size, "little")
            event = append_event(state, {
                "kind": "memory_write", "address": hx32(address),
                "relative_address": f"+0x{relative:x}", "size": size,
                "old_value_hex": before.hex(), "new_value_hex": new_bytes.hex(),
                "value_hex": f"0x{stored:0{size * 2}x}",
                "fields": field_labels(relative, size),
            })
            state["writes"].append(event)

    handles.append(vm.hook_add(ucmod.UC_HOOK_MEM_READ | ucmod.UC_HOOK_MEM_WRITE,
                               memory_hook, begin=OBJECT, end=OBJECT + OBJECT_SIZE - 1))

    def external_hook(cpu: ucmod.Uc, pc: int, _size: int, _user_data: Any) -> None:
        before = reg_snapshot(cpu)
        if pc == GRAPHICS_SET_RENDER:
            name = "Graphics::SetRenderState"
            arg0 = cpu.reg_read(arm.UC_ARM_REG_R0)
            arg1 = cpu.reg_read(arm.UC_ARM_REG_R1)
            value: int | None = arg1
            args = {"state": arg0, "value": arg1}
        elif pc == GRAPHICS_SET_SAMPLER:
            name = "Graphics::SetSamplerState"
            arg0 = cpu.reg_read(arm.UC_ARM_REG_R0)
            arg1 = cpu.reg_read(arm.UC_ARM_REG_R1)
            value = cpu.reg_read(arm.UC_ARM_REG_R2)
            args = {"stage": arg0, "state": arg1, "value": value,
                    "slot": arg0 * 10 + arg1}
        else:
            raise RuntimeError(f"unexpected external hook PC {pc:#x}")
        lr = cpu.reg_read(arm.UC_ARM_REG_LR)
        call = append_event(state, {
            "kind": "external_call", "function": name, "entry": hx32(pc),
            "arguments": {key: hx32(item) for key, item in args.items()},
            "owner_self": hx32(OBJECT),
            "self_fields_at_call": external_snapshot(cpu, name, arg0, arg1, value),
            "return_policy": "skip external function body; branch to call-site LR",
            "lr": hx32(lr),
        })
        state["calls"].append(call)
        cpu.reg_write(arm.UC_ARM_REG_PC, lr)
        if before != reg_snapshot(cpu):
            state["register_mismatches"] += 1

    for address in (GRAPHICS_SET_RENDER, GRAPHICS_SET_SAMPLER):
        handles.append(vm.hook_add(ucmod.UC_HOOK_CODE, external_hook,
                                   begin=address, end=address))

    if function == "Flush":
        for address, phase, register in ((0x168174, "render_state", arm.UC_ARM_REG_R12),
                                         (0x168214, "sampler_state", arm.UC_ARM_REG_R11)):
            def scan_hook(cpu: ucmod.Uc, pc: int, _size: int, _user_data: Any,
                          scan_phase: str = phase, scan_reg: int = register) -> None:
                index = cpu.reg_read(scan_reg)
                event = append_event(state, {
                    "kind": "scan_index", "phase": scan_phase,
                    "instruction": hx32(pc), "index": index,
                })
                state["scans"].append(event)
            handles.append(vm.hook_add(ucmod.UC_HOOK_CODE, scan_hook,
                                       begin=address, end=address))
    return state, handles


def close_hooks(vm: ucmod.Uc, handles: list[Any]) -> None:
    for handle in reversed(handles):
        vm.hook_del(handle)


def run_guest(vm: ucmod.Uc, entry: int, label: str,
              state: dict[str, Any], handles: list[Any],
              initial_registers: dict[int, int] | None = None) -> dict[str, Any]:
    reset_registers(vm)
    vm.reg_write(arm.UC_ARM_REG_R0, OBJECT)
    for register, value in (initial_registers or {}).items():
        vm.reg_write(register, value)
    try:
        vm.emu_start(entry, STOP, count=20000)
    except ucmod.UcError as exc:
        pc = vm.reg_read(arm.UC_ARM_REG_PC)
        raise RuntimeError({"case": label, "uc_error": str(exc), "pc": hx32(pc),
                            "event_count": len(state["event_stream"])}) from exc
    finally:
        close_hooks(vm, handles)
    pc = vm.reg_read(arm.UC_ARM_REG_PC)
    sp = vm.reg_read(arm.UC_ARM_REG_SP)
    require(pc == STOP, f"{label}: did not reach stop PC ({pc:#x})")
    require(sp == STACK, f"{label}: stack imbalance ({sp:#x})")
    require(state["register_mismatches"] == 0,
            f"{label}: external entry hook changed non-PC guest registers")
    return {"pc": hx32(pc), "sp": hx32(sp),
            "r0_return": hx32(vm.reg_read(arm.UC_ARM_REG_R0))}


def write_array(vm: ucmod.Uc, base_offset: int, values: list[int]) -> None:
    vm.mem_write(OBJECT + base_offset,
                 struct.pack("<" + "I" * len(values), *(u32(value) for value in values)))


def make_setter_fixture(vm: ucmod.Uc, stage: int, state: int,
                         comparison: str) -> dict[str, Any]:
    slot = stage * 10 + state
    base = u32(0xA5100000 + slot * 0x101)
    other = u32(0x5A200000 + slot * 0x203)
    third = u32(0x3C300000 + slot * 0x307)
    if comparison == "current_eq_committed_eq":
        current, committed, value = base, base, base
    elif comparison == "current_eq_committed_ne":
        current, committed, value = base, other, base
    elif comparison == "current_ne_committed_eq":
        current, committed, value = other, base, base
    elif comparison == "current_ne_committed_ne":
        current, committed, value = base, other, third
    else:
        raise ValueError(comparison)

    object_seed(vm)
    dirty_pattern = 0xA5A55A5AF00F0FF0
    total_pattern = 0x5AA5C33C0F0FF00F
    target_bit = (1 << slot) if slot < 64 else 0
    dirty_base = dirty_pattern & ~target_bit
    total_initial = total_pattern & ~target_bit
    if comparison in ("current_eq_committed_eq", "current_eq_committed_ne",
                      "current_ne_committed_eq"):
        sampler_dirty = dirty_base | target_bit
    else:
        sampler_dirty = dirty_base
    write_u64(vm, OBJECT + RENDER_DIRTY, 0x0F0E0D0C0B0A0908)
    write_u64(vm, OBJECT + SAMPLER_DIRTY, sampler_dirty)
    write_u64(vm, OBJECT + TOTAL_DIRTY, total_initial)
    write_u32(vm, OBJECT + SAMPLER_CURRENT + slot * 4, current)
    write_u32(vm, OBJECT + SAMPLER_COMMITTED + slot * 4, committed)

    input_fields = {
        "stage": stage, "state": state, "slot": slot,
        "value": hx32(value), "sampler_current_initial": hx32(current),
        "sampler_committed_initial": hx32(committed),
        "value_equals_current": value == current,
        "value_equals_committed": value == committed,
        "comparison": comparison,
        "sampler_dirty_initial": hx64(read_u64(vm, OBJECT + SAMPLER_DIRTY)),
        "total_dirty_initial": hx64(read_u64(vm, OBJECT + TOTAL_DIRTY)),
        "total_dirty_pre_alias_seed": hx64(total_initial),
        "target_mask_bit_representable": slot < 64,
    }
    before = field_snapshot(vm, slot, sampler=True)
    return {"slot": slot, "value": value, "before": before, "input": input_fields}


def run_setter_case(vm: ucmod.Uc, stage: int, state: int,
                    comparison: str) -> dict[str, Any]:
    fixture = make_setter_fixture(vm, stage, state, comparison)
    trace, hooks = install_case_hooks(vm, "SetSamplerState")
    case_id = f"setter:s{stage}:state{state}:slot{fixture['slot']}:{comparison}"
    run = run_guest(vm, SET_SAMPLER, case_id, trace, hooks,
                    {arm.UC_ARM_REG_R1: stage, arm.UC_ARM_REG_R2: state,
                     arm.UC_ARM_REG_R3: fixture["value"]})
    after = field_snapshot(vm, fixture["slot"], sampler=True)
    changes = {key: {"before": fixture["before"][key], "after": after[key],
                     "changed": fixture["before"][key] != after[key]}
               for key in ("sampler_dirty", "total_dirty", "sampler_current",
                           "sampler_committed")}
    return {
        "case_id": case_id, "function": "RenderStateManager::SetSamplerState",
        "entry": hx32(SET_SAMPLER), "input": fixture["input"],
        "field_before_after": {"before": fixture["before"], "after": after},
        "field_differences": changes,
        "read_events": trace["reads"], "write_events": trace["writes"],
        "external_calls": trace["calls"], "scan_events": trace["scans"],
        "event_stream": trace["event_stream"], "return": run,
        "observer_integrity": {"register_mismatches": trace["register_mismatches"]},
    }


def flush_array_state(vm: ucmod.Uc) -> dict[str, Any]:
    return {
        "render_dirty": hx64(read_u64(vm, OBJECT + RENDER_DIRTY)),
        "sampler_dirty": hx64(read_u64(vm, OBJECT + SAMPLER_DIRTY)),
        "total_dirty": hx64(read_u64(vm, OBJECT + TOTAL_DIRTY)),
        "render_current": [hx32(read_u32(vm, OBJECT + RENDER_CURRENT + i * 4))
                           for i in range(36)],
        "render_committed": [hx32(read_u32(vm, OBJECT + RENDER_COMMITTED + i * 4))
                             for i in range(36)],
        "sampler_current": [hx32(read_u32(vm, OBJECT + SAMPLER_CURRENT + i * 4))
                            for i in range(80)],
        "sampler_committed": [hx32(read_u32(vm, OBJECT + SAMPLER_COMMITTED + i * 4))
                              for i in range(80)],
    }


def seed_flush_fixture(vm: ucmod.Uc, render_mask: int, sampler_mask: int,
                       total_mask: int = 0xD00DFEED12345678) -> dict[str, Any]:
    require(0 <= render_mask <= U64_MASK, "render mask must fit 64 bits")
    require(0 <= sampler_mask <= U64_MASK, "sampler mask must fit 64 bits")
    object_seed(vm)
    render_current = [u32(0xA1000000 | (index * 0x010101)) for index in range(36)]
    render_committed = [u32(0xB2000000 | (index * 0x020203)) for index in range(36)]
    sampler_current = [u32(0xC3000000 | (index * 0x030107)) for index in range(80)]
    sampler_committed = [u32(0xD4000000 | (index * 0x040109)) for index in range(80)]
    write_array(vm, RENDER_CURRENT, render_current)
    write_array(vm, RENDER_COMMITTED, render_committed)
    write_array(vm, SAMPLER_CURRENT, sampler_current)
    write_array(vm, SAMPLER_COMMITTED, sampler_committed)
    write_u64(vm, OBJECT + RENDER_DIRTY, render_mask)
    write_u64(vm, OBJECT + SAMPLER_DIRTY, sampler_mask)
    write_u64(vm, OBJECT + TOTAL_DIRTY, total_mask)
    return {"render_current": render_current, "render_committed": render_committed,
            "sampler_current": sampler_current, "sampler_committed": sampler_committed,
            "initial_fields": flush_array_state(vm)}


def changed_array(before: list[str], after: list[str], base_offset: int,
                  field_name: str) -> list[dict[str, Any]]:
    changes = []
    for index, (old, new) in enumerate(zip(before, after)):
        if old != new:
            changes.append({"index": index, "address": hx32(OBJECT + base_offset + index * 4),
                            "field": f"{field_name}[{index}]", "before": old, "after": new})
    return changes


def run_flush_case(vm: ucmod.Uc, case_id: str, render_mask: int,
                   sampler_mask: int, probe: dict[str, Any]) -> dict[str, Any]:
    fixture = seed_flush_fixture(vm, render_mask, sampler_mask)
    before = fixture["initial_fields"]
    trace, hooks = install_case_hooks(vm, "Flush")
    run = run_guest(vm, FLUSH, case_id, trace, hooks)
    after = flush_array_state(vm)
    render_changes = changed_array(before["render_committed"], after["render_committed"],
                                   RENDER_COMMITTED, "render_committed")
    sampler_changes = changed_array(before["sampler_committed"], after["sampler_committed"],
                                    SAMPLER_COMMITTED, "sampler_committed")
    mask_changes = {name: {"before": before[name], "after": after[name],
                           "changed": before[name] != after[name]}
                    for name in ("render_dirty", "sampler_dirty", "total_dirty")}
    return {
        "case_id": case_id, "function": "RenderStateManager::Flush",
        "entry": hx32(FLUSH),
        "input": {"render_dirty_initial": hx64(render_mask),
                  "sampler_dirty_initial": hx64(sampler_mask),
                  "total_dirty_initial": before["total_dirty"],
                  "render_dirty_width_bits": 64, "sampler_dirty_width_bits": 64,
                  "render_current_seed": before["render_current"],
                  "render_committed_seed": before["render_committed"],
                  "sampler_current_seed": before["sampler_current"],
                  "sampler_committed_seed": before["sampler_committed"],
                  **probe},
        "field_before_after": {"before": before, "after": after},
        "field_differences": {"masks": mask_changes,
                              "render_committed": render_changes,
                              "sampler_committed": sampler_changes,
                              "render_current_unchanged": before["render_current"] == after["render_current"],
                              "sampler_current_unchanged": before["sampler_current"] == after["sampler_current"]},
        "read_events": trace["reads"], "write_events": trace["writes"],
        "external_calls": trace["calls"], "scan_events": trace["scans"],
        "event_stream": trace["event_stream"], "return": run,
        "observer_integrity": {"register_mismatches": trace["register_mismatches"]},
    }


def build_setter_inputs() -> list[tuple[int, int, str]]:
    pairs = [(stage, state) for stage in SETTER_STAGES for state in SETTER_STATES]
    pairs.extend(SETTER_EXTRA_PAIRS)
    return [(stage, state, comparison) for stage, state in pairs
            for comparison in SETTER_COMPARISONS]


def build_flush_cases() -> list[tuple[str, int, int, dict[str, Any]]]:
    cases: list[tuple[str, int, int, dict[str, Any]]] = []
    for bit in RENDER_PROBE_BITS:
        cases.append((f"flush:render_bit_{bit}", 1 << bit, 0,
                      {"probe": "single render_state_dirty bit",
                       "render_dirty_probe_bit": bit,
                       "expected_render_scan_indices": list(range(36))}))
    for bit in range(36, 64):
        cases.append((f"flush:render_high_bit_{bit}", 1 << bit, 0,
                      {"probe": "render_state_dirty bit above scanned range",
                       "render_dirty_probe_bit": bit,
                       "expected_render_scan_indices": list(range(36))}))
    for bit in SAMPLER_PROBE_BITS:
        cases.append((f"flush:sampler_bit_{bit}", 0, 1 << bit,
                      {"probe": "single sampler_dirty bit",
                       "sampler_dirty_probe_bit": bit,
                       "expected_sampler_scan_indices": list(range(80))}))
    cases.append(("flush:sampler_upper_32_bits", 0, 0xFFFFFFFF00000000,
                  {"probe": "sampler_dirty bits 32..63 directly preseeded",
                   "sampler_dirty_probe_bits": list(range(32, 64)),
                   "expected_sampler_scan_indices": list(range(80)),
                   "unrepresentable_sampler_scan_indices": list(range(64, 80))}))
    cases.append(("flush:sampler_all_64_bits", 0, U64_MASK,
                  {"probe": "all representable sampler_dirty bits directly preseeded",
                   "sampler_dirty_probe_bits": list(range(64)),
                   "expected_sampler_scan_indices": list(range(80)),
                   "unrepresentable_sampler_scan_indices": list(range(64, 80))}))
    cases.append(("flush:no_dirty_masks", 0, 0,
                  {"probe": "zero dirty masks; total_dirty is nonzero on entry"}))
    return cases


def expected_flush_slots(render_mask: int, sampler_mask: int) -> tuple[list[int], list[int]]:
    render_slots = [index for index in range(36) if (render_mask >> index) & 1]
    sampler_slots = [index for index in range(64) if (sampler_mask >> index) & 1]
    return render_slots, sampler_slots


def check_setter(records: list[dict[str, Any]], checks: list[dict[str, Any]]) -> None:
    expected_pairs = {(stage, state) for stage in SETTER_STAGES for state in SETTER_STATES}
    observed_pairs = {(row["input"]["stage"], row["input"]["state"])
                      for row in records if row["function"] == "RenderStateManager::SetSamplerState"
                      and row["input"]["stage"] in SETTER_STAGES
                      and row["input"]["state"] in SETTER_STATES}
    checks.append({"name": "setter_stage_state_cartesian_domain",
                   "passed": observed_pairs == expected_pairs,
                   "observed_pairs": len(observed_pairs), "expected_pairs": len(expected_pairs)})
    expected_slots = {0, 9, 10, 31, 32, 60, 63, 64, 70, 79, 80, 89}
    observed_slots = {row["input"]["slot"] for row in records}
    checks.append({"name": "setter_explicit_slot_coverage_including_supplemental_pairs",
                   "passed": expected_slots <= observed_slots,
                   "observed_slots": sorted(observed_slots),
                   "required_slots": sorted(expected_slots)})
    comparison_coverage = {}
    for slot in expected_slots:
        seen = {row["input"]["comparison"] for row in records
                if row["input"]["slot"] == slot}
        comparison_coverage[str(slot)] = sorted(seen)
    checks.append({"name": "all_equality_combinations_for_required_slots",
                   "passed": all(set(v) == set(SETTER_COMPARISONS)
                                 for v in comparison_coverage.values()),
                   "coverage": comparison_coverage})
    basic_failures = []
    dirty_union_failures = []
    observed_64plus = []
    alias_rows = [row for row in records if row["input"]["slot"] == 80]
    for row in records:
        inp = row["input"]
        fields = row["field_differences"]
        slot = inp["slot"]
        if row["return"]["pc"] != hx32(STOP) or row["return"]["sp"] != hx32(STACK):
            basic_failures.append(f"return:{row['case_id']}")
        if row["external_calls"]:
            basic_failures.append(f"unexpected_external_call:{row['case_id']}")
        if fields["sampler_committed"]["changed"]:
            basic_failures.append(f"setter_committed_write:{row['case_id']}")

        before = row["field_before_after"]["before"]
        after = row["field_before_after"]["after"]
        old_dirty = int(before["sampler_dirty"], 16)
        old_total = int(before["total_dirty"], 16)
        render_dirty = int(before["render_dirty"], 16)
        old_current = int(before["sampler_current"], 16)
        old_committed = int(before["sampler_committed"], 16)
        value = int(inp["value"], 16)
        if inp["value_equals_current"]:
            expected_dirty = old_dirty
            expected_total = old_total
            expected_current = old_current
        else:
            bit = 1 << slot if slot < 64 else 0
            expected_dirty = (old_dirty & ~bit if inp["value_equals_committed"]
                              else old_dirty | bit)
            # The original loads +0 (render_dirty), ORs in the updated sampler mask,
            # then stores that result at +944; it does not merge with old +944.
            expected_total = render_dirty | expected_dirty
            expected_current = (expected_total & U32_MASK) if slot == 80 else value
        if int(after["sampler_dirty"], 16) != expected_dirty:
            dirty_union_failures.append(f"sampler_dirty:{row['case_id']}")
        if int(after["total_dirty"], 16) != expected_total:
            dirty_union_failures.append(f"total_dirty:{row['case_id']}")
        if int(after["sampler_current"], 16) != expected_current:
            dirty_union_failures.append(f"sampler_current:{row['case_id']}")
        if int(after["sampler_committed"], 16) != old_committed:
            dirty_union_failures.append(f"sampler_committed:{row['case_id']}")

        if slot >= 64:
            observed_64plus.append({"case_id": row["case_id"],
                                    "sampler_dirty_unchanged": not fields["sampler_dirty"]["changed"],
                                    "value_equals_current": inp["value_equals_current"],
                                    "current_after": fields["sampler_current"]["after"],
                                    "value": inp["value"],
                                    "total_dirty_before": fields["total_dirty"]["before"],
                                    "total_dirty_after": fields["total_dirty"]["after"]})
    checks.append({"name": "setter_returns_and_observed_fields_recorded",
                   "passed": not basic_failures,
                   "failures": basic_failures[:40], "failure_count": len(basic_failures)})
    checks.append({"name": "setter_dirty_union_and_current_write_observed_from_machine_trace",
                   "passed": not dirty_union_failures,
                   "failures": dirty_union_failures[:40],
                   "failure_count": len(dirty_union_failures)})
    checks.append({"name": "setter_slot_64_plus_dirty_mask_is_unchanged",
                   "passed": bool(observed_64plus) and
                       all(item["sampler_dirty_unchanged"] for item in observed_64plus),
                   "observed_cases": len(observed_64plus),
                   "current_and_total_dirty_effects": observed_64plus[:20]})
    alias_ok = bool(alias_rows) and all(
        row["field_before_after"]["before"]["sampler_current"] ==
        "0x" + row["field_before_after"]["before"]["total_dirty"][-8:] and
        row["field_before_after"]["after"]["sampler_current"] ==
        "0x" + row["field_before_after"]["after"]["total_dirty"][-8:]
        for row in alias_rows)
    checks.append({"name": "sampler_current_slot_80_aliases_total_dirty_low_word",
                   "passed": OBJECT + SAMPLER_CURRENT + 80 * 4 == OBJECT + TOTAL_DIRTY and alias_ok,
                   "overlap_address": hx32(OBJECT + TOTAL_DIRTY),
                   "observed_slot_80_cases": len(alias_rows)})


def check_flush(records: list[dict[str, Any]], checks: list[dict[str, Any]]) -> None:
    failures: list[str] = []
    writeback_examples: dict[str, Any] = {}
    for row in records:
        inp = row["input"]
        render_mask = int(inp["render_dirty_initial"], 16)
        sampler_mask = int(inp["sampler_dirty_initial"], 16)
        render_slots, sampler_slots = expected_flush_slots(render_mask, sampler_mask)
        expected_calls: list[tuple[str, int, int]] = []
        expected_calls.extend(("Graphics::SetRenderState", slot,
                               int(row["field_before_after"]["before"]["render_current"][slot], 16))
                              for slot in render_slots)
        expected_calls.extend(("Graphics::SetSamplerState", slot,
                               int(row["field_before_after"]["before"]["sampler_current"][slot], 16))
                              for slot in sampler_slots)
        got_calls: list[tuple[str, int, int]] = []
        for call in row["external_calls"]:
            args = call["arguments"]
            if call["function"] == "Graphics::SetRenderState":
                got_calls.append((call["function"], int(args["state"], 16), int(args["value"], 16)))
            else:
                got_calls.append((call["function"], int(args["slot"], 16), int(args["value"], 16)))
        if got_calls != expected_calls:
            failures.append(f"call_sequence:{row['case_id']}")
        after = row["field_before_after"]["after"]
        if any(after[key] != hx64(0) for key in ("render_dirty", "sampler_dirty", "total_dirty")):
            failures.append(f"dirty_masks_not_cleared:{row['case_id']}")
        if not row["field_differences"]["render_current_unchanged"]:
            failures.append(f"render_current_changed:{row['case_id']}")
        if not row["field_differences"]["sampler_current_unchanged"]:
            failures.append(f"sampler_current_changed:{row['case_id']}")
        if row["return"]["pc"] != hx32(STOP) or row["return"]["sp"] != hx32(STACK):
            failures.append(f"return:{row['case_id']}")

        expected_render_scan = list(range(36)) if render_mask else []
        expected_sampler_scan = list(range(80)) if sampler_mask else []
        got_render_scan = [event["index"] for event in row["scan_events"]
                           if event["phase"] == "render_state"]
        got_sampler_scan = [event["index"] for event in row["scan_events"]
                            if event["phase"] == "sampler_state"]
        if got_render_scan != expected_render_scan:
            failures.append(f"render_scan_domain:{row['case_id']}")
        if got_sampler_scan != expected_sampler_scan:
            failures.append(f"sampler_scan_domain:{row['case_id']}")

        committed_writes = [event for event in row["write_events"]
                            if any(label.startswith("render_committed[") or
                                   label.startswith("sampler_committed[")
                                   for label in event["fields"])]
        expected_write_count = len(render_slots) + len(sampler_slots)
        if len(committed_writes) != expected_write_count:
            failures.append(f"commit_write_count:{row['case_id']}")
        for function, slot, value in expected_calls:
            if function == "Graphics::SetRenderState":
                address = OBJECT + RENDER_COMMITTED + slot * 4
                field = f"render_committed[{slot}]"
            else:
                address = OBJECT + SAMPLER_COMMITTED + slot * 4
                field = f"sampler_committed[{slot}]"
            matches = [event for event in committed_writes
                       if int(event["address"], 16) == address and
                       int(event["value_hex"], 16) == value and field in event["fields"]]
            if len(matches) != 1:
                failures.append(f"commit_address_value:{row['case_id']}:{field}")
            else:
                call = next((item for item in row["external_calls"]
                             if item["function"] == function and
                             (int(item["arguments"]["state"], 16) == slot if function == "Graphics::SetRenderState"
                              else int(item["arguments"]["slot"], 16) == slot)), None)
                if call is None or matches[0]["seq"] <= call["seq"]:
                    failures.append(f"writeback_order:{row['case_id']}:{field}")
                if row["case_id"] == "flush:render_bit_0" and slot == 0:
                    writeback_examples["first_render_state"] = {
                        "call_seq": call["seq"] if call else None,
                        "write_seq": matches[0]["seq"],
                        "address": matches[0]["address"],
                        "relative_address": matches[0]["relative_address"],
                        "value": hx32(value),
                    }
                if row["case_id"] == "flush:sampler_bit_0" and slot == 0:
                    writeback_examples["first_sampler_state"] = {
                        "call_seq": call["seq"] if call else None,
                        "write_seq": matches[0]["seq"],
                        "address": matches[0]["address"],
                        "relative_address": matches[0]["relative_address"],
                        "value": hx32(value),
                    }

    all_bits = next((row for row in records if row["case_id"] == "flush:sampler_all_64_bits"), None)
    high_upper = next((row for row in records if row["case_id"] == "flush:sampler_upper_32_bits"), None)
    high_checks = {"all_ones_scan_reaches_0_through_79": False,
                   "all_ones_external_slots_0_through_63_only": False,
                   "upper_word_calls_32_through_63_only": False}
    if all_bits:
        scans = [event["index"] for event in all_bits["scan_events"]
                 if event["phase"] == "sampler_state"]
        slots = [int(call["arguments"]["slot"], 16) for call in all_bits["external_calls"]
                 if call["function"] == "Graphics::SetSamplerState"]
        committed_indices = [change["index"] for change in
                             all_bits["field_differences"]["sampler_committed"]]
        high_checks["all_ones_scan_reaches_0_through_79"] = scans == list(range(80))
        high_checks["all_ones_external_slots_0_through_63_only"] = slots == list(range(64))
        high_checks["all_ones_committed_slots_0_through_63_only"] = committed_indices == list(range(64))
    if high_upper:
        slots = [int(call["arguments"]["slot"], 16) for call in high_upper["external_calls"]
                 if call["function"] == "Graphics::SetSamplerState"]
        high_checks["upper_word_calls_32_through_63_only"] = slots == list(range(32, 64))
    checks.append({"name": "flush_call_writeback_mask_clear_and_scan_contract",
                   "passed": not failures,
                   "failures": failures[:60], "failure_count": len(failures),
                   "case_count": len(records), "writeback_examples": writeback_examples})
    checks.append({"name": "flush_scans_sampler_indices_64_to_79_but_64bit_mask_cannot_select_them",
                   "passed": all(high_checks.values()), "observed": high_checks,
                   "explanation": "The 64-bit sampler_dirty mask is fully set in the probe; original Flush visits 0..79, calls and writes back only 0..63. Bits 64..79 do not exist in the 64-bit field."})
    render_high_rows = [row for row in records if row["case_id"].startswith("flush:render_high_bit_")]
    high_render_ok = len(render_high_rows) == 28 and all(not row["external_calls"] for row in render_high_rows)
    checks.append({"name": "render_dirty_bits_36_through_63_are_not_dispatched",
                   "passed": high_render_ok, "probes": len(render_high_rows),
                   "expected_bits": list(range(36, 64))})


def check_determinism(vm: ucmod.Uc, checks: list[dict[str, Any]],
                      setter_seed: tuple[int, int, str],
                      flush_seed: tuple[str, int, int, dict[str, Any]]) -> None:
    stage, state, comparison = setter_seed
    first_setter = run_setter_case(vm, stage, state, comparison)
    repeat_setter = run_setter_case(vm, stage, state, comparison)
    setter_same = json.dumps(first_setter, sort_keys=True, separators=(",", ":")) == json.dumps(
        repeat_setter, sort_keys=True, separators=(",", ":"))
    case_id, render_mask, sampler_mask, probe = flush_seed
    first_flush = run_flush_case(vm, case_id, render_mask, sampler_mask, probe)
    repeat_flush = run_flush_case(vm, case_id, render_mask, sampler_mask, probe)
    flush_same = json.dumps(first_flush, sort_keys=True, separators=(",", ":")) == json.dumps(
        repeat_flush, sort_keys=True, separators=(",", ":"))
    checks.append({"name": "same_input_repeats_have_identical_original_traces",
                   "passed": setter_same and flush_same,
                   "setter_case": first_setter["case_id"], "setter_identical": setter_same,
                   "setter_first_trace_sha256": sha256(json.dumps(first_setter["event_stream"],
                       sort_keys=True, separators=(",", ":")).encode()),
                   "setter_repeat_trace_sha256": sha256(json.dumps(repeat_setter["event_stream"],
                       sort_keys=True, separators=(",", ":")).encode()),
                   "flush_case": case_id, "flush_identical": flush_same,
                   "flush_first_trace_sha256": sha256(json.dumps(first_flush["event_stream"],
                       sort_keys=True, separators=(",", ":")).encode()),
                   "flush_repeat_trace_sha256": sha256(json.dumps(repeat_flush["event_stream"],
                       sort_keys=True, separators=(",", ":")).encode())})


def make_out_path(value: str | None) -> Path:
    scratch = Path(os.environ.get("TMPDIR", "/data/data/com.termux/files/usr/tmp")).resolve()
    out = (Path(value).expanduser() if value else
           scratch / "wl72_rsf_b_render_state_flush_trace.json").resolve()
    try:
        out.relative_to(scratch)
    except ValueError as exc:
        raise ValueError(f"--out must be under TMPDIR ({scratch})") from exc
    require(out.name.startswith("wl72_rsf_b_"), "--out basename must start with wl72_rsf_b_")
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", help="JSON trace under $TMPDIR/wl72_rsf_b_*")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out_path = make_out_path(args.out)
    records: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    fatal_error: str | None = None
    elf_meta: dict[str, Any] = {"path": str(ORACLE), "expected_sha256": PINNED_SHA256}
    mapping: dict[str, Any] = {}
    try:
        require(sys.executable == EXPECTED_PYTHON,
                f"must run with {EXPECTED_PYTHON}; actual sys.executable={sys.executable}")
        require(platform.python_version() == "3.14.10",
                f"unexpected Python version: {platform.python_version()}")
        require(ucmod.__version__ == "2.1.4", f"unexpected Unicorn version: {ucmod.__version__}")
        require(__import__("elftools").__version__ == "0.33",
                f"unexpected pyelftools version: {__import__('elftools').__version__}")
        raw = ORACLE.read_bytes()
        elf = pin_elf(raw)
        elf_meta.update({"sha256": sha256(raw), "elfclass": elf.elfclass,
                         "machine": elf.header["e_machine"], "little_endian": elf.little_endian,
                         "symbols": {name: {"va": hx32(va), "size": size}
                                     for name, (va, size) in SYMBOL_PINS.items()}})
        vm, mapping = load_image(raw, elf)
        setter_inputs = build_setter_inputs()
        for stage, state, comparison in setter_inputs:
            records.append(run_setter_case(vm, stage, state, comparison))
        flush_specs = build_flush_cases()
        for case_id, render_mask, sampler_mask, probe in flush_specs:
            records.append(run_flush_case(vm, case_id, render_mask, sampler_mask, probe))
        setter_records = [row for row in records
                          if row["function"] == "RenderStateManager::SetSamplerState"]
        flush_records = [row for row in records if row["function"] == "RenderStateManager::Flush"]
        check_setter(setter_records, checks)
        check_flush(flush_records, checks)
        check_determinism(vm, checks,
                          (8, 9, "current_ne_committed_ne"),
                          next(item for item in flush_specs
                               if item[0] == "flush:sampler_all_64_bits"))
        checks.append({"name": "all_guest_runs_reached_sentinel_and_preserved_stack",
                       "passed": all(row["return"]["pc"] == hx32(STOP) and
                                     row["return"]["sp"] == hx32(STACK)
                                     for row in records),
                       "completed_cases": len(records)})
        checks.append({"name": "all_external_observers_preserved_non_pc_registers",
                       "passed": all(row["observer_integrity"]["register_mismatches"] == 0
                                     for row in records),
                       "observed_cases": len(records)})
        checks.append({"name": "required_json_trace_streams_present",
                       "passed": all(all(key in row for key in
                                         ("input", "field_before_after", "field_differences",
                                          "read_events", "write_events", "external_calls",
                                          "event_stream")) for row in records),
                       "observed_cases": len(records)})
    except Exception as exc:
        fatal_error = f"{type(exc).__name__}: {exc}"
        checks.append({"name": "execution_completed", "passed": False,
                       "error": fatal_error})
        raw = b""

    failed = [check for check in checks if not check.get("passed", False)]
    setter_count = sum(row.get("function") == "RenderStateManager::SetSamplerState"
                       for row in records)
    flush_count = sum(row.get("function") == "RenderStateManager::Flush" for row in records)
    all_events = sum(len(row.get("event_stream", [])) for row in records)
    report = {
        "schema": "render-state-flush-oracle/v1",
        "evidence": "Pinned ARMv7 ELF instructions executed directly under Unicorn; Graphics entry hooks record arguments and return through LR without executing their bodies.",
        "elf": elf_meta,
        "runtime": {"python": platform.python_version(), "python_executable": sys.executable,
                    "unicorn": ucmod.__version__, "elftools": __import__("elftools").__version__,
                    "architecture": "ARMv7 ARM state", "mapping": mapping},
        "fixture": {"object_base": hx32(OBJECT), "object_size_bytes": OBJECT_SIZE,
                    "object_seed": "word-index-distinguishable 32-bit sentinels, overwritten only for declared fields",
                    "stop_pc": hx32(STOP), "stack_pointer": hx32(STACK)},
        "case_count": len(records), "setter_case_count": setter_count,
        "flush_case_count": flush_count, "event_count": all_events,
        "self_checks": checks, "self_checks_passed": len(checks) - len(failed),
        "self_checks_failed": len(failed), "fatal_error": fatal_error,
        "cases": records,
    }
    payload = (json.dumps(report, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True) + "\n").encode()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(payload)
    summary = {"out": str(out_path), "trace_sha256": sha256(payload),
               "total_cases": len(records), "setter_cases": setter_count,
               "flush_cases": flush_count, "events": all_events,
               "self_checks_passed": len(checks) - len(failed),
               "self_checks_failed": len(failed), "fatal_error": fatal_error}
    print(json.dumps(summary, sort_keys=True))
    return 1 if failed or fatal_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
