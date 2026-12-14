#!/data/data/com.termux/files/usr/bin/python3
"""Run the pinned ARMv7 Graphics::SetRenderState bytes in Unicorn.

This is an independent original-instruction observation arm. It does not read,
import, or derive expectations from any C translation. Use the pinned Termux
Python interpreter and write traces only below $TMPDIR/wl72_grs_b_*.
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
FUNCTION_NAME = "_ZN8Graphics14SetRenderStateE12eRenderStatej"
FUNCTION_VA = 0x17FD24
FUNCTION_SIZE = 1924

PAGE = 0x1000
STOP = 0x02000000
STACK = 0x02100800
HOOK_BASE = 0x00800000
MAX_STACK_WORDS = 8
U32_MASK = 0xFFFFFFFF
PF_W = 2

BASE_VALUES = (0, 1, 2, 3, 0x100, 0x7FFFFFFF, 0xFFFFFFFF)
# Raw enum candidates, deliberately recorded as integers; labels are not used
# as behavioral expectations. The explicit 0x1d01 input is retained verbatim.
ENUM_VALUES = (
    0x1D01,
    *range(0x0200, 0x0208),
    *range(0x0300, 0x0309),
    0x0404, 0x0405, 0x0408,
    0x0B44, 0x0B71, 0x0B90, 0x0BE2,
    0x1B00, 0x1B01, 0x1B02,
)
INVALID_STATES = (0, 33, 0x80000000, 0xFFFFFFFF)
INVALID_VALUES = (0, 0xFFFFFFFF)

# GL entry-point arity hints are only used to label true stack-passed args.
# Every call also records the raw stack words, so unknown signatures retain data.
GL_ARITY = {
    "glAlphaFunc": 2, "glActiveTexture": 1, "glBlendColor": 4,
    "glBlendEquation": 1, "glBlendEquationSeparate": 2, "glBlendFunc": 2,
    "glBlendFuncSeparate": 4, "glClearColor": 4, "glClearDepth": 1,
    "glClearDepthf": 1, "glCullFace": 1, "glDepthFunc": 1,
    "glDepthMask": 1, "glDepthRange": 2, "glDepthRangef": 2,
    "glDisable": 1, "glEnable": 1, "glFogf": 2, "glFogfv": 2,
    "glFrontFace": 1, "glHint": 2, "glLineWidth": 1, "glLogicOp": 1,
    "glMaterialf": 3, "glMaterialfv": 4, "glPointSize": 1,
    "glPolygonMode": 2, "glPolygonOffset": 2, "glSampleCoverage": 2,
    "glScissor": 4, "glShadeModel": 1, "glStencilFunc": 3,
    "glStencilFuncSeparate": 4, "glStencilMask": 1,
    "glStencilMaskSeparate": 2, "glStencilOp": 3,
    "glStencilOpSeparate": 4, "glTexEnvf": 3, "glTexEnvi": 3,
    "glTexParameterf": 3, "glTexParameteri": 3, "glViewport": 4,
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def u32(value: int) -> int:
    return int(value) & U32_MASK


def hx(value: int) -> str:
    return f"0x{u32(value):08x}"


def require(condition: bool, label: str) -> None:
    if not condition:
        raise RuntimeError(label)


def va_file_offset(elf: ELFFile, va: int, size: int = 4) -> int:
    for seg in elf.iter_segments():
        if seg["p_type"] == "PT_LOAD":
            lo = int(seg["p_vaddr"])
            hi = lo + int(seg["p_filesz"])
            if lo <= va and va + size <= hi:
                return int(seg["p_offset"]) + va - lo
    raise ValueError(f"VA {va:#x} is not file-backed")


def file_word(raw: bytes, elf: ELFFile, va: int) -> int:
    return struct.unpack_from("<I", raw, va_file_offset(elf, va))[0]


def load_segments(elf: ELFFile) -> list[dict[str, int]]:
    result = []
    for seg in elf.iter_segments():
        if seg["p_type"] != "PT_LOAD":
            continue
        result.append({
            "va": int(seg["p_vaddr"]),
            "filesz": int(seg["p_filesz"]),
            "memsz": int(seg["p_memsz"]),
            "flags": int(seg["p_flags"]),
        })
    return result


def pin_elf(raw: bytes) -> tuple[ELFFile, list[dict[str, int]], list[dict[str, Any]], list[dict[str, Any]]]:
    digest = sha256(raw)
    require(digest == PINNED_SHA256, f"pinned ELF SHA-256 mismatch: {digest}")
    elf = ELFFile(io.BytesIO(raw))
    require(elf.elfclass == 32, "expected ELF32")
    require(elf.header["e_machine"] == "EM_ARM", "expected EM_ARM")
    require(elf.little_endian, "expected little-endian ELF")
    symtab = elf.get_section_by_name(".dynsym")
    require(symtab is not None, "missing .dynsym")
    targets = symtab.get_symbol_by_name(FUNCTION_NAME) or []
    require(len(targets) == 1, f"target symbol count for {FUNCTION_NAME}: {len(targets)}")
    target = targets[0]
    require(int(target["st_value"]) == FUNCTION_VA, "target symbol VA mismatch")
    require(int(target["st_size"]) == FUNCTION_SIZE, "target symbol size mismatch")
    require(target["st_info"]["type"] == "STT_FUNC", "target is not STT_FUNC")

    segments = load_segments(elf)
    writable = [s for s in segments if s["flags"] & PF_W]

    def in_writable(va: int, size: int = 1) -> bool:
        return any(s["va"] <= va and va + size <= s["va"] + s["memsz"] for s in writable)

    function_ptrs = []
    objects = []
    for sym in symtab.iter_symbols():
        name = sym.name
        va = int(sym["st_value"])
        size = int(sym["st_size"])
        if name.startswith("FuncPtr_gl"):
            require(sym["st_info"]["type"] == "STT_OBJECT", f"{name} is not an object")
            require(size >= 4, f"{name} has short function-pointer slot ({size})")
            require(0x479000 <= va < 0x47A000, f"{name} outside expected 0x479xxx data area: {va:#x}")
            require(in_writable(va, 4), f"{name} slot is not in writable PT_LOAD")
            function_ptrs.append({"name": name, "gl_name": name[len("FuncPtr_"):], "va": va, "size": size})
        if sym["st_info"]["type"] == "STT_OBJECT" and size > 0 and in_writable(va, size):
            objects.append({"name": name, "va": va, "size": size})

    require(bool(function_ptrs), "no FuncPtr_gl* slots found in .dynsym")
    function_ptrs.sort(key=lambda x: (x["va"], x["name"]))
    slots = [x["va"] for x in function_ptrs]
    require(len(slots) == len(set(slots)), "aliased FuncPtr_gl* slots need manual disambiguation")
    objects.sort(key=lambda x: (x["va"], x["name"], x["size"]))
    return elf, segments, function_ptrs, objects


def reserve(vm: ucmod.Uc, mapped: set[int], va: int, size: int) -> None:
    first = va & ~(PAGE - 1)
    end = (va + size + PAGE - 1) & ~(PAGE - 1)
    for page in range(first, end, PAGE):
        if page not in mapped:
            vm.mem_map(page, PAGE)
            mapped.add(page)


def load_image(raw: bytes, elf: ELFFile, segments: list[dict[str, int]],
               function_ptrs: list[dict[str, Any]]) -> tuple[ucmod.Uc, dict[str, Any], list[tuple[int, bytes]]]:
    vm = ucmod.Uc(ucmod.UC_ARCH_ARM, ucmod.UC_MODE_ARM)
    vm.ctl_set_cpu_model(arm.UC_CPU_ARM_CORTEX_A15)
    vm.reg_write(arm.UC_ARM_REG_C1_C0_2, 0x00F00000)
    vm.reg_write(arm.UC_ARM_REG_FPEXC, 0x40000000)
    mapped: set[int] = set()
    for seginfo, seg in zip(segments, (s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD")):
        va = seginfo["va"]
        filesz = seginfo["filesz"]
        memsz = seginfo["memsz"]
        reserve(vm, mapped, va, memsz)
        vm.mem_write(va, seg.data())
        if memsz > filesz:
            vm.mem_write(va + filesz, bytes(memsz - filesz))

    relative_count = 0
    for section in elf.iter_sections():
        if section.header["sh_type"] not in ("SHT_REL", "SHT_RELA"):
            continue
        for rel in section.iter_relocations():
            if int(rel["r_info_type"]) != 23:  # R_ARM_RELATIVE
                continue
            target = int(rel["r_offset"])
            if "r_addend" in rel.entry:
                addend = int(rel.entry["r_addend"])
            else:
                addend = struct.unpack("<I", vm.mem_read(target, 4))[0]
            vm.mem_write(target, struct.pack("<I", u32(addend)))
            relative_count += 1

    for va in (STOP, STACK - PAGE, HOOK_BASE):
        reserve(vm, mapped, va, PAGE * (3 if va == STACK - PAGE else 1))
    hook_map = {}
    for index, item in enumerate(function_ptrs):
        hook_va = HOOK_BASE + index * 4
        require(hook_va + 4 <= HOOK_BASE + PAGE, "too many GL hooks for one page")
        vm.mem_write(hook_va, struct.pack("<I", 0xE12FFF1E))  # bx lr
        before = struct.unpack("<I", vm.mem_read(item["va"], 4))[0]
        vm.mem_write(item["va"], struct.pack("<I", hook_va))
        item["hook_va"] = hook_va
        item["original_slot_value"] = before
        hook_map[hook_va] = item

    writable_baseline = []
    for s in segments:
        if s["flags"] & PF_W:
            writable_baseline.append((s["va"], bytes(vm.mem_read(s["va"], s["memsz"]))))

    return vm, {
        "segments": segments,
        "writable_segment_count": len(writable_baseline),
        "relative_relocations": relative_count,
        "load_bias": 0,
        "mapped_pages": len(mapped),
        "gl_hook_count": len(hook_map),
    }, writable_baseline


def symbol_overlaps(symbols: list[dict[str, Any]], address: int, size: int) -> list[dict[str, Any]]:
    end = address + size
    out = []
    for sym in symbols:
        sym_end = sym["va"] + sym["size"]
        if address < sym_end and sym["va"] < end:
            out.append({"name": sym["name"], "address": hx(sym["va"]), "size": sym["size"],
                        "offset": address - sym["va"] if address >= sym["va"] else None})
    return out


def read_symbols(vm: ucmod.Uc, symbols: list[dict[str, Any]]) -> dict[tuple[str, int, int], bytes]:
    result = {}
    for sym in symbols:
        key = (sym["name"], sym["va"], sym["size"])
        result[key] = bytes(vm.mem_read(sym["va"], sym["size"]))
    return result


def run_case(vm: ucmod.Uc, spec: dict[str, Any], hook_map: dict[int, dict[str, Any]],
             writable_baseline: list[tuple[int, bytes]], data_segments: list[dict[str, int]],
             symbols: list[dict[str, Any]]) -> dict[str, Any]:
    # Reset only writable original-image ranges to the loaded/relocated/hooked baseline.
    for va, image in writable_baseline:
        vm.mem_write(va, image)
    vm.mem_write(STACK - PAGE, bytes(PAGE * 3))
    vm.reg_write(arm.UC_ARM_REG_CPSR, 0x10)
    for i in range(13):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{i}"), 0)
    vm.reg_write(arm.UC_ARM_REG_R0, u32(spec["state"]))
    vm.reg_write(arm.UC_ARM_REG_R1, u32(spec["value"]))
    vm.reg_write(arm.UC_ARM_REG_SP, STACK)
    vm.reg_write(arm.UC_ARM_REG_LR, STOP)
    vm.reg_write(arm.UC_ARM_REG_FPSCR, 0)
    vm.reg_write(arm.UC_ARM_REG_FPEXC, 0x40000000)
    for i in range(32):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_D{i}"), 0)

    calls: list[dict[str, Any]] = []
    global_writes: list[dict[str, Any]] = []
    timeline_sequence = 0
    pending: list[dict[str, Any]] = []
    guest_instruction_count = 0

    writable_ranges = [(s["va"], s["va"] + s["memsz"])
                       for s in data_segments if s["flags"] & PF_W]

    def overlaps_writable(address: int, size: int) -> bool:
        return any(address < hi and lo < address + size for lo, hi in writable_ranges)

    def next_timeline() -> int:
        nonlocal timeline_sequence
        timeline_sequence += 1
        return timeline_sequence

    def flush_pending(cpu: ucmod.Uc) -> None:
        while pending:
            row = pending.pop(0)
            row["after_bytes"] = bytes(cpu.mem_read(row["address_int"], row["size"])).hex()
            row["after_u32_if_4"] = hx(struct.unpack("<I", bytes.fromhex(row["after_bytes"]))[0]) \
                if row["size"] == 4 else None

    def observe_write(cpu: ucmod.Uc, access: int, address: int, size: int, value: int, user_data: Any) -> None:
        if not overlaps_writable(address, size):
            return
        flush_pending(cpu)
        before = bytes(cpu.mem_read(address, size))
        mask = (1 << (size * 8)) - 1
        predicted = (int(value) & mask).to_bytes(size, "little", signed=False)
        record = {
            "seq": len(global_writes) + 1,
            "timeline_seq": next_timeline(),
            "address": hx(address),
            "size": size,
            "before_bytes": before.hex(),
            "write_value": hx(value),
            "write_bytes_from_hook_value": predicted.hex(),
            "after_bytes": None,
            "symbols": symbol_overlaps(symbols, address, size),
            "address_int": address,
        }
        global_writes.append(record)
        pending.append(record)

    def observe_code(cpu: ucmod.Uc, address: int, size: int, user_data: Any) -> None:
        nonlocal guest_instruction_count
        guest_instruction_count += 1
        flush_pending(cpu)
        hook = hook_map.get(address)
        if hook is None:
            return
        sp = cpu.reg_read(arm.UC_ARM_REG_SP)
        stack_words = []
        for i in range(MAX_STACK_WORDS):
            word = struct.unpack("<I", cpu.mem_read(sp + i * 4, 4))[0]
            stack_words.append(hx(word))
        gl_name = hook["gl_name"]
        arity = GL_ARITY.get(gl_name)
        extra_count = max(0, arity - 4) if arity is not None else None
        call = {
            "seq": len(calls) + 1,
            "timeline_seq": next_timeline(),
            "gl_name": gl_name,
            "hook_va": hx(address),
            "r0": hx(cpu.reg_read(arm.UC_ARM_REG_R0)),
            "r1": hx(cpu.reg_read(arm.UC_ARM_REG_R1)),
            "r2": hx(cpu.reg_read(arm.UC_ARM_REG_R2)),
            "r3": hx(cpu.reg_read(arm.UC_ARM_REG_R3)),
            "stack_words_at_sp": stack_words,
            "stack_extra_args": stack_words[:extra_count] if extra_count is not None else None,
            "stack_extra_arity": extra_count,
        }
        calls.append(call)

    write_hook = vm.hook_add(ucmod.UC_HOOK_MEM_WRITE, observe_write)
    code_hook = vm.hook_add(ucmod.UC_HOOK_CODE, observe_code)
    faults: list[dict[str, Any]] = []

    def observe_invalid(cpu: ucmod.Uc, access: int, address: int, size: int,
                       value: int, user_data: Any) -> bool:
        faults.append({"access": access, "address": hx(address), "size": size, "value": hx(value)})
        return False

    invalid_hook = vm.hook_add(ucmod.UC_HOOK_MEM_INVALID, observe_invalid)
    try:
        try:
            vm.emu_start(FUNCTION_VA, STOP, count=100000)
        except ucmod.UcError as exc:
            raise RuntimeError({"case": spec["case_id"], "uc_error": str(exc),
                                "pc": hx(vm.reg_read(arm.UC_ARM_REG_PC)), "faults": faults,
                                "gl_calls": calls, "global_writes": global_writes}) from exc
    finally:
        vm.hook_del(write_hook)
        vm.hook_del(code_hook)
        vm.hook_del(invalid_hook)
    flush_pending(vm)

    final_pc = vm.reg_read(arm.UC_ARM_REG_PC)
    final_sp = vm.reg_read(arm.UC_ARM_REG_SP)
    require(final_pc == STOP, f"{spec['case_id']}: returned to {final_pc:#x}, not sentinel")
    require(final_sp == STACK, f"{spec['case_id']}: stack imbalance {final_sp:#x}")
    for row in global_writes:
        row.pop("address_int", None)

    changes_by_symbol: dict[tuple[str, str, int], list[dict[str, Any]]] = {}
    for write in global_writes:
        for sym in write["symbols"]:
            key = (sym["name"], sym["address"], sym["size"])
            changes_by_symbol.setdefault(key, []).append({
                "address": write["address"], "size": write["size"],
                "before_bytes": write["before_bytes"], "after_bytes": write["after_bytes"],
            })
    changes = [{"name": name, "address": address, "size": size, "writes": writes}
               for (name, address, size), writes in sorted(changes_by_symbol.items())]

    return {
        "case_id": spec["case_id"],
        "input": {"state": spec["state"], "state_hex": hx(spec["state"]),
                  "value": spec["value"], "value_hex": hx(spec["value"])},
        "gl_calls": calls,
        "global_writes": global_writes,
        "global_symbol_changes": changes,
        "return": {"pc": hx(final_pc), "sp": hx(final_sp),
                   "guest_instruction_count": guest_instruction_count},
    }


def build_specs() -> list[dict[str, Any]]:
    values = list(dict.fromkeys((*BASE_VALUES, *ENUM_VALUES)))
    specs = []
    for state in range(1, 33):
        for value in values:
            specs.append({"case_id": f"state:{state}:value:{value:08x}", "state": state, "value": value})
    for state in INVALID_STATES:
        for value in INVALID_VALUES:
            specs.append({"case_id": f"invalid-state:{state:08x}:value:{value:08x}",
                          "state": state, "value": value})
    return specs


def value_outcome_key(row: dict[str, Any]) -> str:
    return json.dumps({
        "gl": [{k: call[k] for k in ("gl_name", "r0", "r1", "r2", "r3", "stack_extra_args")}
               for call in row["gl_calls"]],
        "writes": [{"address": w["address"], "size": w["size"],
                    "before": w["before_bytes"], "after": w["after_bytes"],
                    "symbols": [s["name"] for s in w["symbols"]]}
                   for w in row["global_writes"]],
    }, sort_keys=True, separators=(",", ":"))


def summarize_states(records: list[dict[str, Any]], specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    summaries = []
    by_state: dict[int, list[dict[str, Any]]] = {state: [] for state in range(1, 33)}
    for row in records:
        state = row["input"]["state"]
        if 1 <= state <= 32:
            by_state[state].append(row)
    for state in range(1, 33):
        rows = by_state[state]
        groups: dict[str, dict[str, Any]] = {}
        sequence_groups: dict[tuple[str, ...], dict[str, Any]] = {}
        all_symbols = set()
        all_functions = set()
        for row in rows:
            key = value_outcome_key(row)
            group = groups.setdefault(key, {"count": 0, "values": [], "gl_sequence": [], "write_symbols": []})
            group["count"] += 1
            group["values"].append(row["input"]["value_hex"])
            seq = [call["gl_name"] for call in row["gl_calls"]]
            syms = sorted({s["name"] for w in row["global_writes"] for s in w["symbols"]})
            group["gl_sequence"] = seq
            group["write_symbols"] = syms
            all_symbols.update(syms)
            all_functions.update(seq)
            seq_key = tuple(seq)
            seq_row = sequence_groups.setdefault(seq_key, {"case_count": 0, "values": [], "write_symbols": set()})
            seq_row["case_count"] += 1
            seq_row["values"].append(row["input"]["value_hex"])
            seq_row["write_symbols"].update(syms)
        outcomes = []
        for group in groups.values():
            outcomes.append({
                "case_count": group["count"],
                "values": group["values"],
                "gl_sequence": group["gl_sequence"],
                "write_symbols": group["write_symbols"],
            })
        outcomes.sort(key=lambda x: (x["gl_sequence"], x["write_symbols"], x["values"]))
        call_sequences = [{"sequence": list(seq), "case_count": row["case_count"],
                           "values": row["values"], "write_symbols": sorted(row["write_symbols"])}
                          for seq, row in sequence_groups.items()]
        call_sequences.sort(key=lambda x: (x["sequence"], x["write_symbols"]))
        has_gl = bool(all_functions)
        has_writes = bool(all_symbols)
        classification = ("gl_calls_and_global_writes" if has_gl and has_writes else
                          "gl_calls_only" if has_gl else
                          "global_write_only" if has_writes else "no_effect")
        summaries.append({
            "state": state,
            "classification": classification,
            "values_tested": len(rows),
            "distinct_outcomes": len(outcomes),
            "gl_functions": sorted(all_functions),
            "global_symbols_written": sorted(all_symbols),
            "call_sequences": call_sequences,
            "outcomes": outcomes,
        })
    return summaries


def inspect_report(elf: ELFFile, segments: list[dict[str, int]],
                   function_ptrs: list[dict[str, Any]], objects: list[dict[str, Any]]) -> dict[str, Any]:
    symtab = elf.get_section_by_name(".dynsym")
    target = (symtab.get_symbol_by_name(FUNCTION_NAME) or [None])[0]
    return {
        "elf_sha256": PINNED_SHA256,
        "architecture": "ELF32 ARM little-endian",
        "function": {"name": FUNCTION_NAME, "va": hx(FUNCTION_VA), "size": FUNCTION_SIZE,
                     "dynsym_binding": target["st_info"]["bind"] if target else None},
        "segments": segments,
        "funcptr_gl_slots": function_ptrs,
        "writable_dynsym_object_count": len(objects),
    }


def make_out_path(value: str | None) -> Path:
    scratch = Path(os.environ.get("TMPDIR", "/data/data/com.termux/files/home/.hermes/cache/scratch")).resolve()
    out = (Path(value).expanduser() if value else scratch / "wl72_grs_b_render_state_trace.json").resolve()
    try:
        out.relative_to(scratch)
    except ValueError as exc:
        raise ValueError(f"--out must be under TMPDIR ({scratch})") from exc
    require(out.name.startswith("wl72_grs_b_"), "--out basename must start with wl72_grs_b_")
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", help="JSON path under $TMPDIR with basename wl72_grs_b_*")
    parser.add_argument("--inspect-only", action="store_true",
                        help="print pinned ELF symbol and GL-slot inventory without executing cases")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.inspect_only:
        raw = ORACLE.read_bytes()
        elf, segments, function_ptrs, objects = pin_elf(raw)
        print(json.dumps(inspect_report(elf, segments, function_ptrs, objects), sort_keys=True))
        return 0

    out_path = make_out_path(args.out)
    raw = ORACLE.read_bytes()
    elf, segments, function_ptrs, symbols = pin_elf(raw)
    vm, mapping, writable_baseline = load_image(raw, elf, segments, function_ptrs)
    hook_map = {HOOK_BASE + i * 4: {**item, "hook_va": HOOK_BASE + i * 4}
                for i, item in enumerate(function_ptrs)}
    specs = build_specs()
    records = []
    checks = []
    fatal_error = None
    try:
        for spec in specs:
            records.append(run_case(vm, spec, hook_map, writable_baseline, segments, symbols))

        invalid_rows = [r for r in records if r["input"]["state"] not in range(1, 33)]
        invalid_clean = all(not r["gl_calls"] and not r["global_writes"] and not r["global_symbol_changes"]
                            for r in invalid_rows)
        checks.append({"name": "state_zero_and_out_of_range_are_side_effect_free",
                       "passed": invalid_clean, "cases": len(invalid_rows),
                       "offending_cases": [r["case_id"] for r in invalid_rows
                                           if r["gl_calls"] or r["global_writes"] or r["global_symbol_changes"]][:20]})

        valid_rows = [r for r in records if 1 <= r["input"]["state"] <= 32]
        valid_domain = {r["input"]["state"] for r in valid_rows} == set(range(1, 33))
        expected_values = list(dict.fromkeys((*BASE_VALUES, *ENUM_VALUES)))
        per_state_values = {state: {r["input"]["value"] for r in valid_rows if r["input"]["state"] == state}
                            for state in range(1, 33)}
        full_values = all(v == set(expected_values) for v in per_state_values.values())
        checks.append({"name": "all_32_states_have_complete_discriminant_value_roster",
                       "passed": valid_domain and full_values,
                       "valid_cases": len(valid_rows), "states": len(per_state_values),
                       "values_per_state": len(expected_values),
                       "missing_values_by_state": {str(k): sorted(set(expected_values) - v)
                                                   for k, v in per_state_values.items() if v != set(expected_values)}})

        # Repeat an executed input after a full image reset and compare the complete
        # call/write/return trace, not a translated expectation.
        repeat_spec = specs[0]
        first = records[0]
        repeated = run_case(vm, repeat_spec, hook_map, writable_baseline, segments, symbols)
        deterministic = json.dumps(first, sort_keys=True, separators=(",", ":")) == json.dumps(
            repeated, sort_keys=True, separators=(",", ":"))
        checks.append({"name": "same_input_repeat_has_identical_original_trace",
                       "passed": deterministic, "case_id": repeat_spec["case_id"],
                       "first_trace_sha256": sha256(json.dumps(first, sort_keys=True,
                           separators=(",", ":")).encode()),
                       "repeat_trace_sha256": sha256(json.dumps(repeated, sort_keys=True,
                           separators=(",", ":")).encode())})

        checks.append({"name": "all_cases_return_to_sentinel_with_balanced_stack",
                       "passed": all(r["return"]["pc"] == hx(STOP) and r["return"]["sp"] == hx(STACK)
                                     for r in records), "completed_cases": len(records)})
        # Re-establish the known setup image and verify the actual guest pointer cells,
        # not just the Python hook map, still contain their one-to-one hook addresses.
        for va, image in writable_baseline:
            vm.mem_write(va, image)
        redirected = all(struct.unpack("<I", vm.mem_read(item["va"], 4))[0] == item["hook_va"]
                         for item in function_ptrs)
        checks.append({"name": "all_dynsym_funcptr_slots_contain_distinct_synthetic_hook_addresses",
                       "passed": redirected and len(hook_map) == len(function_ptrs) and
                           len(set(hook_map)) == len(function_ptrs),
                       "slots": len(function_ptrs), "verified_memory_cells": sum(
                           struct.unpack("<I", vm.mem_read(item["va"], 4))[0] == item["hook_va"]
                           for item in function_ptrs)})
        writes_complete = all(w["after_bytes"] is not None for row in records for w in row["global_writes"])
        checks.append({"name": "every_global_write_has_before_and_after_bytes",
                       "passed": writes_complete,
                       "global_writes": sum(len(row["global_writes"]) for row in records)})
    except Exception as exc:
        fatal_error = f"{type(exc).__name__}: {exc}"
        checks.append({"name": "execution_completed", "passed": False, "error": fatal_error})

    summaries = summarize_states(records, specs)
    failed = [check for check in checks if not check.get("passed", False)]
    report = {
        "schema": "graphics-render-state-original-oracle/v1",
        "evidence": "pinned ARMv7 original machine instructions executed directly under Unicorn; no C translation read/imported",
        "elf": str(ORACLE),
        "elf_sha256": sha256(raw),
        "script": {"path": str(Path(__file__).resolve()), "sha256": sha256(Path(__file__).read_bytes())},
        "symbol": {"name": FUNCTION_NAME, "va": hx(FUNCTION_VA), "size": FUNCTION_SIZE},
        "runtime": {"python": platform.python_version(), "python_executable": sys.executable,
                    "unicorn": ucmod.__version__, "elftools": __import__("elftools").__version__,
                    "architecture": "ARMv7 ARM state", "mapping": mapping},
        "coverage": {"states": list(range(1, 33)),
                     "base_values": [hx(x) for x in BASE_VALUES],
                     "enum_candidates": [hx(x) for x in ENUM_VALUES],
                     "invalid_states": [hx(x) for x in INVALID_STATES],
                     "invalid_values": [hx(x) for x in INVALID_VALUES]},
        "case_count": len(records),
        "self_checks": checks,
        "self_checks_passed": len(checks) - len(failed),
        "self_checks_failed": len(failed),
        "fatal_error": fatal_error,
        "function_pointer_slots": [{"name": x["name"], "gl_name": x["gl_name"],
                                     "address": hx(x["va"]), "hook_address": hx(HOOK_BASE + i * 4),
                                     "original_slot_value": hx(x["original_slot_value"])}
                                    for i, x in enumerate(function_ptrs)],
        "state_summary": summaries,
        "cases": records,
    }
    payload = (json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(payload)
    summary = {
        "out": str(out_path),
        "trace_sha256": sha256(payload),
        "total_cases": len(records),
        "self_checks_passed": len(checks) - len(failed),
        "self_checks_failed": len(failed),
        "gl_calls": sum(len(row.get("gl_calls", [])) for row in records),
        "global_writes": sum(len(row.get("global_writes", [])) for row in records),
        "gl_function_pointer_slots": len(function_ptrs),
        "fatal_error": fatal_error,
    }
    print(json.dumps(summary, sort_keys=True))
    for state in summaries:
        sequence_text = " | ".join(
            f"{','.join(item['sequence']) or '∅'}×{item['case_count']}"
            for item in state["call_sequences"]
        ) or "∅"
        print(f"STATE {state['state']:02d}: {state['classification']}; values={state['values_tested']}; "
              f"GL-sequences={sequence_text}; "
              f"writes={','.join(state['global_symbols_written']) or '∅'}; "
              f"exact_outcomes={state['distinct_outcomes']}")
    return 1 if failed or fatal_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
