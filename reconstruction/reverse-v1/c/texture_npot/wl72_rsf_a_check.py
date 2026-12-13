#!/data/data/com.termux/files/usr/bin/python3
"""Build the recovered ARMv7 entries and exercise them in Unicorn."""
from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from typing import NoReturn

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

ROOT = Path(__file__).resolve().parent
PYTHON = Path("/data/data/com.termux/files/usr/bin/python3")
ORIGINAL = Path("/data/data/com.termux/files/home/cally-oracle/libyoyo.so")
ORIGINAL_SHA256 = "3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a"
SOURCE = ROOT / "render_state_flush.c"
DRIVER = ROOT / "wl72_rsf_a_test.c"
HEADER = ROOT / "render_state_flush.h"
SELF_BASE = 0x30000000
SELF_SIZE = 952
STACK_BASE = 0x70000000
STACK_SIZE = 0x10000
RETURN_SENTINEL = 0x7FFF0000
PAGE_SIZE = 0x1000
U32_MAX = 0xFFFFFFFF

REQUIRED_SYMBOLS = {
    "rsm_set_sampler_state",
    "rsm_flush",
    "wl72_rsf_a_call_set",
    "wl72_rsf_a_call_flush",
    "graphics_set_render_state",
    "graphics_set_sampler_state",
    "wl72_rsf_a_render_calls",
    "wl72_rsf_a_render_overflow",
    "wl72_rsf_a_render_log_state",
    "wl72_rsf_a_render_log_value",
    "wl72_rsf_a_sampler_calls",
    "wl72_rsf_a_sampler_overflow",
    "wl72_rsf_a_sampler_log_stage",
    "wl72_rsf_a_sampler_log_state",
    "wl72_rsf_a_sampler_log_value",
    "wl72_rsf_a_set_wrapper_calls",
    "wl72_rsf_a_flush_wrapper_calls",
    "wl72_rsf_a_mutate_manager",
    "wl72_rsf_a_mutate_render_index",
    "wl72_rsf_a_mutate_render_value",
    "wl72_rsf_a_mutate_sampler_slot",
    "wl72_rsf_a_mutate_sampler_value",
}


def fail(message: str) -> NoReturn:
    print(f"FAIL: {message}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def ensure(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_command(command: list[str]) -> str:
    print("$ " + " ".join(command), flush=True)
    completed = subprocess.run(
        command,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if completed.stdout:
        print(completed.stdout, end="" if completed.stdout.endswith("\n") else "\n")
    print(f"COMMAND_RC={completed.returncode}", flush=True)
    if completed.returncode != 0:
        fail(f"command rc={completed.returncode}: {' '.join(command)}")
    return completed.stdout


def verify_header() -> str:
    ensure(HEADER.is_file(), f"missing shared header: {HEADER}")
    raw = HEADER.read_bytes()
    text = raw.decode("utf-8")
    required = (
        "uint32_t reserved_10[36];",
        "offsetof(RenderStateManager, sampler_committed) == 0xa0",
        "offsetof(RenderStateManager, render_state_current) == 0x1e0",
        "offsetof(RenderStateManager, sampler_current) == 0x270",
        "offsetof(RenderStateManager, total_dirty) == 944",
        "void rsm_set_sampler_state(RenderStateManager *self, int stage, uint32_t state, uint32_t value);",
        "void rsm_flush(RenderStateManager *self);",
    )
    for fragment in required:
        ensure(fragment in text, f"latest shared header is missing required contract: {fragment}")
    header_sha = hashlib.sha256(raw).hexdigest()
    print(f"HEADER_SHA256={header_sha} reserved_10_words=36 struct_size_expected={SELF_SIZE}")
    return header_sha


def parse_disassembly(text: str) -> dict[int, tuple[str, str, str]]:
    instructions: dict[int, tuple[str, str, str]] = {}
    pattern = re.compile(
        r"^\s*([0-9a-fA-F]+):\s+([0-9a-fA-F]{8})\s+([A-Za-z0-9_.]+)(?:\s+(.*))?$"
    )
    for line in text.splitlines():
        match = pattern.match(line)
        if match:
            address = int(match.group(1), 16)
            instructions[address] = (
                match.group(2).lower(),
                match.group(3).lower(),
                (match.group(4) or "").strip(),
            )
    return instructions


def verify_original() -> None:
    ensure(ORIGINAL.is_file(), f"missing pinned original ELF: {ORIGINAL}")
    raw = ORIGINAL.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    ensure(actual_sha == ORIGINAL_SHA256,
           f"original ELF sha256 mismatch: expected={ORIGINAL_SHA256}, got={actual_sha}")
    elf = ELFFile(io.BytesIO(raw))
    ensure(elf.elfclass == 32 and elf.header["e_machine"] == "EM_ARM",
           f"original ABI mismatch: class={elf.elfclass}, machine={elf.header['e_machine']}")
    print(f"PINNED_ORIGINAL sha256={actual_sha} abi=ARMv7-ELF32")

    objdump = shutil.which("llvm-objdump")
    ensure(objdump is not None, "llvm-objdump not found")
    disassembly = run_command([
        objdump,
        "-d",
        "--start-address=0x168134",
        "--stop-address=0x168294",
        str(ORIGINAL),
    ])
    insns = parse_disassembly(disassembly)
    expected_words = {
        0x168154: "e1a09000",  # r9 = self
        0x168158: "e3a0c000",  # i = 0
        0x16815C: "ea000004",  # first probe is bit 0
        0x168160: "e28cc001",  # non-hit path increments i
        0x168164: "e2899004",  # non-hit path advances r9 by 4
        0x168168: "e35c0024",  # bound is 36
        0x16816C: "0a000015",  # exit after index 35
        0x168170: "e898000c",  # reload render dirty mask
        0x168198: "0afffff0",  # no-hit path advances to the next index
        0x16819C: "e59911e0",  # call value from current[i]
        0x1681B0: "e2899004",  # add r9, r9, #4 after the callback
        0x1681B4: "e59931dc",  # ldr r3, [r9, #0x1dc]
        0x1681C0: "e589300c",  # str r3, [r9, #0xc]
        0x1681C4: "1affffe9",  # next i, preserving r9=i*4
        0x1681F0: "e1a0a008",  # r10 = self
        0x1681F4: "e3a0b000",  # slot = 0
        0x1681FC: "e28bb001",  # no-hit path increments slot
        0x168200: "e28aa004",  # no-hit path advances r10 by 4
        0x168204: "e35b0050",  # sampler loop bound is 80
        0x16820C: "e5982008",  # reload sampler_dirty low word
        0x168210: "e598300c",  # reload sampler_dirty high word
        0x168214: "e1a04b32",  # ARM register-shift expansion starts
        0x168228: "e1a05b33",  # high-word shift result
        0x168244: "e59a2270",  # ldr current[slot] before r10 advances
        0x168248: "e28aa004",  # add r10, r10, #4
        0x168258: "e28bb001",  # slot increments before external call
        0x16825C: "eb006093",  # Graphics::SetSamplerState call
        0x168260: "e59a326c",  # reload current[slot] after callback
        0x168268: "e58a309c",  # store to committed[slot]
        0x16826C: "1affffe6",  # next slot re-reads dirty mask
        0x168278: "e1c820f8",  # clear sampler_dirty
        0x168288: "e18820f1",  # clear total_dirty at +944
    }
    for address, word in expected_words.items():
        found = insns.get(address)
        ensure(found is not None, f"original disassembly omitted 0x{address:x}")
        ensure(found[0] == word,
               f"original instruction drift at 0x{address:x}: expected {word}, got {found[0]}")

    for index in (0, 1, 35):
        r9_before = 4 * index
        r9_after = r9_before + 4
        source = r9_after + 0x1DC
        destination = r9_after + 0x0C
        ensure(source == 0x1E0 + 4 * index,
               f"render source address derivation failed at i={index}")
        ensure(destination == 0x10 + 4 * index,
               f"render writeback address derivation failed at i={index}")
        print(
            f"ORIGINAL_RENDER_WRITEBACK i={index} r9:self+0x{r9_before:x}->self+0x{r9_after:x} "
            f"ldr:self+0x{source:x}=render_state_current[{index}] "
            f"str:self+0x{destination:x}=reserved_10[{index}]"
        )

    for slot in (0, 31, 32, 63, 64, 79):
        r10_before = 4 * slot
        r10_after = r10_before + 4
        first_read = r10_before + 0x270
        reload = r10_after + 0x26C
        committed = r10_after + 0x9C
        ensure(first_read == 0x270 + 4 * slot, f"sampler source derivation failed at slot={slot}")
        ensure(reload == 0x270 + 4 * slot, f"sampler reload derivation failed at slot={slot}")
        ensure(committed == 0xA0 + 4 * slot,
               f"sampler committed address derivation failed at slot={slot}")
    print("ORIGINAL_SAMPLER_WRITEBACK verified: current[slot] is reloaded after callback; "
          "committed[slot] destination is self+0xa0+4*slot")


def put32(buf: bytearray, offset: int, value: int) -> None:
    struct.pack_into("<I", buf, offset, value & U32_MAX)


def put64(buf: bytearray, offset: int, value: int) -> None:
    struct.pack_into("<Q", buf, offset, value & 0xFFFFFFFFFFFFFFFF)


def make_manager(seed: int) -> bytearray:
    data = bytearray(SELF_SIZE)
    put64(data, 0x000, 0)
    put64(data, 0x008, 0)
    for index in range(36):
        put32(data, 0x010 + 4 * index, 0xA1000000 | ((seed & 0xFF) << 12) | index)
    for index in range(80):
        put32(data, 0x0A0 + 4 * index, 0xB2000000 | ((seed & 0xFF) << 12) | index)
    for index in range(36):
        put32(data, 0x1E0 + 4 * index, 0xC3000000 | ((seed & 0xFF) << 12) | index)
    for index in range(80):
        put32(data, 0x270 + 4 * index, 0xD4000000 | ((seed & 0xFF) << 12) | index)
    put64(data, 944, 0xE500000000000000 | seed)
    return data


def get32(uc: Uc, address: int) -> int:
    return int.from_bytes(uc.mem_read(address, 4), "little")


def load_candidate(uc: Uc, path: Path) -> dict[str, int]:
    raw = path.read_bytes()
    elf = ELFFile(io.BytesIO(raw))
    ensure(elf.elfclass == 32 and elf.header["e_machine"] == "EM_ARM",
           f"candidate ABI mismatch: class={elf.elfclass}, machine={elf.header['e_machine']}")
    ensure(elf.header["e_type"] == "ET_EXEC", f"candidate must be fixed-address ET_EXEC, got {elf.header['e_type']}")

    symbols: dict[str, int] = {}
    symtab = elf.get_section_by_name(".symtab")
    ensure(symtab is not None, "candidate ELF has no .symtab")
    for symbol in symtab.iter_symbols():
        if symbol.name in REQUIRED_SYMBOLS:
            symbols[symbol.name] = int(symbol["st_value"])
    missing = sorted(REQUIRED_SYMBOLS - symbols.keys())
    ensure(not missing, f"candidate ELF missing required symbols: {missing}")

    pages: set[int] = set()
    loads: list[tuple[int, bytes, int, int]] = []
    for segment in elf.iter_segments():
        if segment["p_type"] != "PT_LOAD":
            continue
        start = int(segment["p_vaddr"])
        filesz = int(segment["p_filesz"])
        memsz = int(segment["p_memsz"])
        if memsz == 0:
            continue
        end = start + memsz
        pages.update(range(start & ~(PAGE_SIZE - 1), (end + PAGE_SIZE - 1) & ~(PAGE_SIZE - 1), PAGE_SIZE))
        loads.append((start, bytes(segment.data()), filesz, memsz))
    ensure(bool(loads), "candidate ELF has no PT_LOAD segments")
    forbidden_pages = {
        SELF_BASE & ~(PAGE_SIZE - 1),
        STACK_BASE & ~(PAGE_SIZE - 1),
        RETURN_SENTINEL & ~(PAGE_SIZE - 1),
    }
    ensure(not (pages & forbidden_pages), "candidate PT_LOAD overlaps a Unicorn fixture mapping")
    for page in sorted(pages):
        uc.mem_map(page, PAGE_SIZE)
    for start, payload, filesz, memsz in loads:
        ensure(filesz <= memsz and len(payload) >= filesz, "invalid candidate PT_LOAD size")
        if filesz:
            uc.mem_write(start, payload[:filesz])
    uc.mem_map(SELF_BASE, PAGE_SIZE)
    uc.mem_map(STACK_BASE, STACK_SIZE)
    uc.mem_map(RETURN_SENTINEL, PAGE_SIZE)
    return symbols


def new_machine(path: Path) -> tuple[Uc, dict[str, int]]:
    machine = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    symbols = load_candidate(machine, path)
    return machine, symbols


def reset_observers(uc: Uc, symbols: dict[str, int], mutate_render_index: int = U32_MAX,
                    mutate_render_value: int = 0, mutate_sampler_slot: int = U32_MAX,
                    mutate_sampler_value: int = 0) -> None:
    counters = (
        "wl72_rsf_a_render_calls",
        "wl72_rsf_a_render_overflow",
        "wl72_rsf_a_sampler_calls",
        "wl72_rsf_a_sampler_overflow",
        "wl72_rsf_a_set_wrapper_calls",
        "wl72_rsf_a_flush_wrapper_calls",
    )
    for name in counters:
        uc.mem_write(symbols[name], b"\x00" * 4)
    arrays = (
        ("wl72_rsf_a_render_log_state", 36),
        ("wl72_rsf_a_render_log_value", 36),
        ("wl72_rsf_a_sampler_log_stage", 80),
        ("wl72_rsf_a_sampler_log_state", 80),
        ("wl72_rsf_a_sampler_log_value", 80),
    )
    for name, count in arrays:
        uc.mem_write(symbols[name], b"\x00" * (4 * count))
    uc.mem_write(symbols["wl72_rsf_a_mutate_manager"],
                 struct.pack("<I", SELF_BASE if (mutate_render_index != U32_MAX or
                                                 mutate_sampler_slot != U32_MAX) else 0))
    for name, value in (
        ("wl72_rsf_a_mutate_render_index", mutate_render_index),
        ("wl72_rsf_a_mutate_render_value", mutate_render_value),
        ("wl72_rsf_a_mutate_sampler_slot", mutate_sampler_slot),
        ("wl72_rsf_a_mutate_sampler_value", mutate_sampler_value),
    ):
        uc.mem_write(symbols[name], struct.pack("<I", value & U32_MAX))


def execute(uc: Uc, symbols: dict[str, int], entry: str, args: tuple[int, ...], case_name: str) -> None:
    returned = False

    def hook(machine: Uc, address: int, _size: int, _user: object) -> None:
        nonlocal returned
        if address == RETURN_SENTINEL:
            returned = True
            machine.emu_stop()

    uc.hook_add(UC_HOOK_CODE, hook)
    registers = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
    for register, value in zip(registers, args):
        uc.reg_write(register, value & U32_MAX)
    uc.reg_write(UC_ARM_REG_SP, (STACK_BASE + STACK_SIZE - 8) & ~7)
    uc.reg_write(UC_ARM_REG_LR, RETURN_SENTINEL)
    try:
        uc.emu_start(symbols[entry], RETURN_SENTINEL + 4, count=100000)
    except Exception as exc:
        fail(f"{case_name}: Unicorn exception {type(exc).__name__}: {exc}")
    ensure(returned, f"{case_name}: did not return to sentinel; PC=0x{uc.reg_read(UC_ARM_REG_PC):08x}")
    ensure(uc.reg_read(UC_ARM_REG_PC) == RETURN_SENTINEL,
           f"{case_name}: stop PC mismatch: 0x{uc.reg_read(UC_ARM_REG_PC):08x}")


def expect_self(uc: Uc, expected: bytes, case_name: str) -> None:
    actual = bytes(uc.mem_read(SELF_BASE, SELF_SIZE))
    if actual != expected:
        differences = [index for index, pair in enumerate(zip(expected, actual)) if pair[0] != pair[1]]
        first = differences[0]
        fail(f"{case_name}: RenderStateManager byte mismatch at +0x{first:x}: "
             f"expected={expected[first]:02x}, got={actual[first]:02x}, "
             f"differing_bytes={len(differences)}")


def expect_word(uc: Uc, symbols: dict[str, int], name: str, expected: int, case_name: str) -> None:
    actual = get32(uc, symbols[name])
    ensure(actual == (expected & U32_MAX),
           f"{case_name}: {name} expected=0x{expected & U32_MAX:08x}, got=0x{actual:08x}")


def expect_array(uc: Uc, symbols: dict[str, int], name: str, expected: list[int], case_name: str) -> None:
    address = symbols[name]
    actual = [get32(uc, address + 4 * index) for index in range(len(expected))]
    ensure(actual == [value & U32_MAX for value in expected],
           f"{case_name}: {name} expected={expected}, got={actual}")


def test_set_unchanged(path: Path) -> None:
    case = "set_equal_value_early_return"
    uc, symbols = new_machine(path)
    before = make_manager(1)
    slot = 31
    stage, state = divmod(slot, 10)
    value = 0xFEED0031
    put32(before, 0x270 + 4 * slot, value)
    put32(before, 0x0A0 + 4 * slot, value ^ 0xFFFFFFFF)
    put64(before, 8, (1 << 31) | (1 << 50) | (1 << 63))
    original_total = 0xA500000000000042
    put64(before, 944, original_total)
    uc.mem_write(SELF_BASE, bytes(before))
    reset_observers(uc, symbols)
    execute(uc, symbols, "wl72_rsf_a_call_set", (SELF_BASE, stage, state, value), case)
    expect_self(uc, bytes(before), case)
    expect_word(uc, symbols, "wl72_rsf_a_set_wrapper_calls", 1, case)
    expect_word(uc, symbols, "wl72_rsf_a_render_calls", 0, case)
    expect_word(uc, symbols, "wl72_rsf_a_sampler_calls", 0, case)
    print(f"PASS_CASE {case}")


def test_set_slot(path: Path, slot: int, committed_equal: bool, old_dirty: int) -> None:
    relation = "clear" if committed_equal else "set"
    case = f"set_slot{slot}_{relation}_dirty"
    uc, symbols = new_machine(path)
    before = make_manager(10 + slot)
    stage, state = divmod(slot, 10)
    value = (0xF1000000 | slot) & U32_MAX
    put32(before, 0x270 + 4 * slot, 0x11000000 | slot)
    put32(before, 0x0A0 + 4 * slot, value if committed_equal else (value ^ 0x01000000))
    put64(before, 8, old_dirty)
    old_total = 0x8000000000000100 | slot
    put64(before, 944, old_total)
    expected = bytearray(before)

    mask = (1 << slot) if slot < 64 else 0
    if committed_equal:
        expected_dirty = old_dirty & ~mask
    else:
        expected_dirty = old_dirty | mask
    expected_dirty &= 0xFFFFFFFFFFFFFFFF
    put32(expected, 0x270 + 4 * slot, value)
    put64(expected, 8, expected_dirty)
    # Original 0x167f4c ldrd [r0] reads render_state_dirty and overwrites total_dirty.
    expected_total = int.from_bytes(before[0:8], "little") | expected_dirty
    put64(expected, 944, expected_total)

    uc.mem_write(SELF_BASE, bytes(before))
    reset_observers(uc, symbols)
    execute(uc, symbols, "wl72_rsf_a_call_set", (SELF_BASE, stage, state, value), case)
    expect_self(uc, bytes(expected), case)
    expect_word(uc, symbols, "wl72_rsf_a_set_wrapper_calls", 1, case)
    expect_word(uc, symbols, "wl72_rsf_a_render_calls", 0, case)
    expect_word(uc, symbols, "wl72_rsf_a_sampler_calls", 0, case)
    print(f"PASS_CASE {case} sampler_dirty=0x{expected_dirty:016x} "
          f"total_dirty=0x{expected_total:016x}")


def test_flush_combined(path: Path) -> None:
    case = "flush_boundaries_reloads_and_three_masks"
    uc, symbols = new_machine(path)
    before = make_manager(37)
    render_dirty = (1 << 0) | (1 << 1) | (1 << 35) | (1 << 36)
    sampler_dirty = (1 << 0) | (1 << 31) | (1 << 32) | (1 << 63)
    put64(before, 0, render_dirty)
    put64(before, 8, sampler_dirty)
    put64(before, 944, 0xF000000000000123)

    render_mutation = 0xF1550001
    sampler_mutation = 0xF3220032
    original_render_values = [int.from_bytes(before[0x1E0 + 4 * i:0x1E4 + 4 * i], "little")
                              for i in (0, 1, 35)]
    sampler_slots = (0, 31, 32, 63)
    original_sampler_values = [int.from_bytes(before[0x270 + 4 * slot:0x274 + 4 * slot], "little")
                               for slot in sampler_slots]

    expected = bytearray(before)
    put32(expected, 0x1E0 + 4 * 1, render_mutation)
    for index, value in ((0, original_render_values[0]),
                         (1, render_mutation),
                         (35, original_render_values[2])):
        put32(expected, 0x010 + 4 * index, value)
    put32(expected, 0x270 + 4 * 32, sampler_mutation)
    for slot in (0, 31, 32, 63):
        value = sampler_mutation if slot == 32 else int.from_bytes(
            before[0x270 + 4 * slot:0x274 + 4 * slot], "little")
        put32(expected, 0x0A0 + 4 * slot, value)
    put64(expected, 0, 0)
    put64(expected, 8, 0)
    put64(expected, 944, 0)

    uc.mem_write(SELF_BASE, bytes(before))
    reset_observers(uc, symbols, mutate_render_index=1, mutate_render_value=render_mutation,
                    mutate_sampler_slot=32, mutate_sampler_value=sampler_mutation)
    execute(uc, symbols, "wl72_rsf_a_call_flush", (SELF_BASE,), case)
    expect_self(uc, bytes(expected), case)
    expect_word(uc, symbols, "wl72_rsf_a_flush_wrapper_calls", 1, case)
    expect_word(uc, symbols, "wl72_rsf_a_render_calls", 3, case)
    expect_word(uc, symbols, "wl72_rsf_a_render_overflow", 0, case)
    expect_array(uc, symbols, "wl72_rsf_a_render_log_state", [0, 1, 35] + [0] * 33, case)
    expect_array(uc, symbols, "wl72_rsf_a_render_log_value",
                 original_render_values + [0] * 33, case)
    expect_word(uc, symbols, "wl72_rsf_a_sampler_calls", 4, case)
    expect_word(uc, symbols, "wl72_rsf_a_sampler_overflow", 0, case)
    expected_stages = [slot // 10 for slot in sampler_slots] + [0] * 76
    expected_states = [slot % 10 for slot in sampler_slots] + [0] * 76
    expected_values = original_sampler_values + [0] * 76
    expect_array(uc, symbols, "wl72_rsf_a_sampler_log_stage", expected_stages, case)
    expect_array(uc, symbols, "wl72_rsf_a_sampler_log_state", expected_states, case)
    expect_array(uc, symbols, "wl72_rsf_a_sampler_log_value", expected_values, case)
    expect_word(uc, symbols, "wl72_rsf_a_flush_wrapper_calls", 1, case)
    print(f"PASS_CASE {case} render_hits=0,1,35 render_bit36=ignored "
          "sampler_hits=0,31,32,63 sampler_slots64,79=unhit masks=0,0,0")


def test_flush_empty(path: Path) -> None:
    case = "flush_empty_masks_only_clears_total"
    uc, symbols = new_machine(path)
    before = make_manager(88)
    put64(before, 0, 0)
    put64(before, 8, 0)
    put64(before, 944, 0x1234567800000000)
    expected = bytearray(before)
    put64(expected, 944, 0)
    uc.mem_write(SELF_BASE, bytes(before))
    reset_observers(uc, symbols)
    execute(uc, symbols, "wl72_rsf_a_call_flush", (SELF_BASE,), case)
    expect_self(uc, bytes(expected), case)
    expect_word(uc, symbols, "wl72_rsf_a_render_calls", 0, case)
    expect_word(uc, symbols, "wl72_rsf_a_sampler_calls", 0, case)
    expect_word(uc, symbols, "wl72_rsf_a_render_overflow", 0, case)
    expect_word(uc, symbols, "wl72_rsf_a_sampler_overflow", 0, case)
    expect_word(uc, symbols, "wl72_rsf_a_flush_wrapper_calls", 1, case)
    print(f"PASS_CASE {case}")


def compile_one(outdir: Path, mode: str, opt_flags: list[str]) -> Path:
    clang = shutil.which("clang")
    lld = shutil.which("ld.lld")
    ensure(clang is not None, "clang not found on PATH")
    ensure(lld is not None, "ld.lld not found on PATH")
    common = [
        clang,
        "--target=armv7a-linux-androideabi",
        "-mfloat-abi=softfp",
        "-mfpu=vfpv3",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-std=c11",
        "-marm",
        "-fno-pic",
        "-fno-pie",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-stack-protector",
        "-I",
        str(ROOT),
    ]
    objects: list[Path] = []
    for source in (SOURCE, DRIVER):
        obj = outdir / f"{mode}_{source.stem}.o"
        run_command(common + opt_flags + ["-c", str(source), "-o", str(obj)])
        objects.append(obj)
    elf_path = outdir / f"{mode}.elf"
    run_command([
        lld,
        "-m", "armelf_linux_eabi",
        "-e", "wl72_rsf_a_call_set",
        "-Ttext=0x10000",
        "--build-id=none",
        *(str(obj) for obj in objects),
        "-o", str(elf_path),
    ])
    print(f"ARTIFACT mode={mode} path={elf_path} sha256={digest(elf_path)}")
    return elf_path


def run_mode(path: Path, mode: str) -> int:
    test_set_unchanged(path)
    cases = (
        (0, True, (1 << 0) | (1 << 3) | (1 << 40) | (1 << 63)),
        (31, False, (1 << 4) | (1 << 63)),
        (32, False, (1 << 7) | (1 << 10)),
        (63, True, (1 << 2) | (1 << 32) | (1 << 63)),
        (64, False, (1 << 5) | (1 << 63)),
        (79, True, (1 << 1) | (1 << 32)),
    )
    for slot, committed_equal, dirty in cases:
        test_set_slot(path, slot, committed_equal, dirty)
    test_flush_combined(path)
    test_flush_empty(path)
    count = 1 + len(cases) + 2
    print(f"PASS_MODE {mode} unicorn_cases={count}")
    return count


def main() -> None:
    ensure(Path(sys.executable).resolve() == PYTHON.resolve(),
           f"wrong Python interpreter: {sys.executable}; required {PYTHON}")
    ensure(__debug__, "Python assertions are disabled; refusing to run")
    header_sha_before = verify_header()
    for path in (SOURCE, DRIVER):
        ensure(path.is_file(), f"missing input: {path}")
    print(f"SOURCE_SHA256={digest(SOURCE)}")
    print(f"DRIVER_SHA256={digest(DRIVER)}")
    print(f"CHECKER_SHA256={digest(Path(__file__))}")
    verify_original()

    tmp_root_text = os.environ.get("TMPDIR")
    ensure(tmp_root_text, "TMPDIR is not set; refusing to write build artifacts elsewhere")
    tmp_root = Path(tmp_root_text).resolve()
    ensure(tmp_root.is_dir(), f"TMPDIR does not exist: {tmp_root}")
    outdir = Path(tempfile.mkdtemp(prefix="wl72_rsf_a_", dir=tmp_root)).resolve()
    ensure(outdir.parent == tmp_root and outdir.name.startswith("wl72_rsf_a_"),
           f"temporary output escaped required root/prefix: {outdir}")
    print(f"OUTDIR={outdir}")

    modes = (
        ("O0", ["-O0"]),
        ("O2", ["-O2"]),
        ("O2_no_inline", ["-O2", "-fno-inline"]),
    )
    total_cases = 0
    for mode, flags in modes:
        elf_path = compile_one(outdir, mode, flags)
        total_cases += run_mode(elf_path, mode)
    ensure(verify_header() == header_sha_before, "shared header changed during the check")
    print(f"ALL PASS modes={len(modes)} total_unicorn_cases={total_cases} "
          f"original_executed=no candidate_executed=yes")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        print(f"FAIL: unexpected {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
