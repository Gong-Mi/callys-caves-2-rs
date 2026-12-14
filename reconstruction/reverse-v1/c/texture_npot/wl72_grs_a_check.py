#!/data/data/com.termux/files/usr/bin/python3
"""Build Graphics render-state C recovery and compare it to pinned ARMv7 code."""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NoReturn

from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_C1_C0_2,
    UC_ARM_REG_FPEXC,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_SP,
)

ROOT = Path(__file__).resolve().parent
PYTHON = Path("/data/data/com.termux/files/usr/bin/python3")
ORACLE = Path("/data/data/com.termux/files/home/cally-oracle/libyoyo.so")
ORACLE_SHA256 = "3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a"
SYMBOL = "_ZN8Graphics14SetRenderStateE12eRenderStatej"
ENTRY = 0x17FD24
SIZE = 1924
STOP = ENTRY + SIZE
PIC_WORD = 0x180230
POOL_START = 0x180234
POOL_END = 0x1802C4
PIC_R4_AT_ZERO_BIAS = 0x003F1C58
ORIGINAL_BIAS = 0x10000000
RETURN_SENTINEL = 0x7FFF0000
STACK_BASE = 0x70000000
STACK_SIZE = 0x10000
STUB_BASE = 0x71000000
PAGE_SIZE = 0x1000

GLOBAL_NAMES = (
    "g_UsingGL2",
    "g_RenderTargetActive",
    "g_ZEnable",
    "g_AlphaTestEnable",
    "g_FogState",
    "g_LightingEnable",
    "g_ColourWriteEnable",
    "g_CullMode",
    "g_AlphaRef",
    "g_SrcFIX",
    "g_DestFIX",
    "g_SrcBlend",
    "g_DestBlend",
    "g_StencilPass",
    "g_StencilFail",
    "g_StencilZFail",
    "g_StencilRef",
    "g_StencilFunc",
    "g_StencilMask",
    "g_FogStart",
    "g_FogEnd",
    "g_FogCol",
)
GL_NAMES = (
    "FuncPtr_glEnable",
    "FuncPtr_glDisable",
    "FuncPtr_glShadeModel",
    "FuncPtr_glDepthMask",
    "FuncPtr_glAlphaFunc",
    "FuncPtr_glBlendFunc",
    "FuncPtr_glDepthFunc",
    "FuncPtr_glFrontFace",
    "FuncPtr_glFogf",
    "FuncPtr_glFogfv",
    "FuncPtr_glHint",
    "FuncPtr_glColorMask",
    "FuncPtr_glStencilFunc",
    "FuncPtr_glStencilOp",
    "FuncPtr_glStencilMask",
)
REQUIRED_SYMBOLS = set(GLOBAL_NAMES) | set(GL_NAMES)
TARGET_ENTRY_SYMBOL = "graphics_render_state"
GL_ARG_COUNTS = {
    "FuncPtr_glEnable": 1,
    "FuncPtr_glDisable": 1,
    "FuncPtr_glShadeModel": 1,
    "FuncPtr_glDepthMask": 1,
    "FuncPtr_glAlphaFunc": 2,
    "FuncPtr_glBlendFunc": 2,
    "FuncPtr_glDepthFunc": 1,
    "FuncPtr_glFrontFace": 1,
    "FuncPtr_glFogf": 2,
    "FuncPtr_glFogfv": 2,
    "FuncPtr_glHint": 2,
    "FuncPtr_glColorMask": 4,
    "FuncPtr_glStencilFunc": 3,
    "FuncPtr_glStencilOp": 3,
    "FuncPtr_glStencilMask": 1,
}
EXPECTED_WRITES = {
    1: {"g_ZEnable"},
    5: {"g_AlphaTestEnable"},
    6: {"g_SrcFIX", "g_SrcBlend"},
    7: {"g_DestFIX", "g_DestBlend"},
    8: {"g_CullMode"},
    10: {"g_AlphaRef"},
    13: {"g_FogState"},
    15: {"g_FogCol"},
    17: {"g_FogStart"},
    18: {"g_FogEnd"},
    21: {"g_LightingEnable"},
    24: {"g_ColourWriteEnable"},
    26: {"g_StencilFail"},
    27: {"g_StencilZFail"},
    28: {"g_StencilPass"},
    29: {"g_StencilFunc"},
    30: {"g_StencilRef"},
    31: {"g_StencilMask"},
}


def fail(message: str) -> NoReturn:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_command(command: list[str]) -> None:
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
    print(f"COMMAND_RC={completed.returncode}")
    if completed.returncode != 0:
        fail(f"command failed (rc={completed.returncode}): {' '.join(command)}")


def elf_snapshot() -> tuple[bytes, ELFFile]:
    require(ORACLE.is_file(), f"missing original ELF: {ORACLE}")
    raw = ORACLE.read_bytes()
    digest = sha256(raw)
    require(digest == ORACLE_SHA256,
            f"original SHA mismatch: expected={ORACLE_SHA256}, actual={digest}")
    elf = ELFFile(io.BytesIO(raw))
    require(elf.elfclass == 32 and elf.header["e_machine"] == "EM_ARM",
            f"wrong original ABI class={elf.elfclass}, machine={elf.header['e_machine']}")
    dynsym = elf.get_section_by_name(".dynsym")
    require(dynsym is not None, "original lacks .dynsym")
    matches = dynsym.get_symbol_by_name(SYMBOL) or []
    require(len(matches) == 1, f"target symbol count={len(matches)}")
    target = matches[0]
    require((int(target["st_value"]), int(target["st_size"])) == (ENTRY, SIZE),
            f"target range={int(target['st_value']):#x}+{int(target['st_size'])}")
    print(f"PINNED_ORIGINAL sha256={digest} abi=ARMv7-ELF32 target={ENTRY:#x}+{SIZE}")
    return raw, elf


def file_offset(elf: ELFFile, va: int, width: int = 4) -> int:
    for segment in elf.iter_segments():
        if segment["p_type"] != "PT_LOAD":
            continue
        start = int(segment["p_vaddr"])
        filesz = int(segment["p_filesz"])
        if start <= va and va + width <= start + filesz:
            return int(segment["p_offset"]) + (va - start)
    raise ValueError(f"VA is not file-backed: {va:#x}+{width}")


def read_u32(raw: bytes, elf: ELFFile, va: int) -> int:
    return struct.unpack_from("<I", raw, file_offset(elf, va))[0]


def signed32(value: int) -> int:
    return value if value < 0x80000000 else value - 0x100000000


def symbol_tables(elf: ELFFile) -> dict[str, tuple[int, int, str]]:
    result: dict[str, tuple[int, int, str]] = {}
    for section_name in (".dynsym", ".symtab"):
        section = elf.get_section_by_name(section_name)
        if section is None:
            continue
        for symbol in section.iter_symbols():
            if symbol.name not in REQUIRED_SYMBOLS and symbol.name != TARGET_ENTRY_SYMBOL:
                continue
            shndx = symbol["st_shndx"]
            if shndx == "SHN_UNDEF" or int(symbol["st_value"]) == 0:
                continue
            value = int(symbol["st_value"])
            size = int(symbol["st_size"])
            kind = str(symbol["st_info"]["type"])
            previous = result.get(symbol.name)
            current = (value, size, kind)
            if previous is not None:
                require(previous == current,
                        f"symbol mismatch across tables for {symbol.name}: {previous} vs {current}")
            else:
                result[symbol.name] = current
    missing = sorted(REQUIRED_SYMBOLS - set(result))
    require(not missing, f"ELF missing required definitions: {missing}")
    return result


def print_bindings(raw: bytes, elf: ELFFile) -> None:
    symbols = symbol_tables(elf)
    relocs: dict[int, tuple[str, int, str, int | None]] = {}
    for section in elf.iter_sections():
        if not isinstance(section, RelocationSection):
            continue
        linked = elf.get_section(int(section["sh_link"]))
        for relocation in section.iter_relocations():
            symbol_index = int(relocation["r_info_sym"])
            symbol_name = linked.get_symbol(symbol_index).name if symbol_index else ""
            addend = int(relocation["r_addend"]) if relocation.is_RELA() else None
            relocs[int(relocation["r_offset"])] = (
                section.name, int(relocation["r_info_type"]), symbol_name, addend
            )

    print("STATE_GLOBAL_SYMBOLS")
    for name in GLOBAL_NAMES:
        print(f"{name}\tvalue={symbols[name][0]:#010x}\tsize={symbols[name][1]}")
    print("GL_FUNCTION_POINTER_SYMBOLS")
    for name in GL_NAMES:
        print(f"{name}\tvalue={symbols[name][0]:#010x}\tsize={symbols[name][1]}")
    pic_word = read_u32(raw, elf, PIC_WORD)
    pc_add = 0x17FD34 + 8
    r4 = pc_add + pic_word
    print(f"PIC_BASE r4=PC(0x17fd34+8={pc_add:#x})+word(0x180230={pic_word:#010x})={r4:#010x}")
    table_specs = (
        ("ConvertBlend eBlend[2..11]", 0x35DB54, 10),
        ("ConvertComparison eCmpFunc[1..7]", 0x35DB80, 7),
        ("ConvertFogMode eFog[0..2]", 0x35DB98, 3),
        ("ConvertStencilOp eStencilOp[2..8]", 0x35DBA4, 7),
    )
    print("CONVERSION_TABLES")
    for label, address, count in table_specs:
        words = [read_u32(raw, elf, address + 4 * index) for index in range(count)]
        print(f"{label} @{address:#010x}: " + ", ".join(f"{word:#010x}" for word in words))
    print("CULL_HELPER_GLOBAL_SLOT")
    for slot in (0x003F00E4,):
        relocation = relocs.get(slot)
        raw_word = read_u32(raw, elf, slot)
        names = [name for name, (value, _size, _kind) in symbols.items() if value == raw_word]
        print(f"slot={slot:#010x} relocation={relocation} addend={raw_word:#010x} target={names or '-'}")
    print("CULL_HELPER_TARGET_DATA")
    for address in range(0x003F23A0, 0x003F23D0, 4):
        word = read_u32(raw, elf, address)
        names = [name for name, (value, _size, _kind) in symbols.items() if value == address]
        print(f"{address:#010x} raw={word:#010x} exact_symbols={names}")
    print("PIC_LITERAL_TO_R_ARM_RELATIVE_DATA_BINDING")
    for literal in range(POOL_START, POOL_END, 4):
        displacement = signed32(read_u32(raw, elf, literal))
        slot = (r4 + displacement) & 0xFFFFFFFF
        relocation = relocs.get(slot)
        if relocation is None:
            print(f"{literal:#010x} -> {slot:#010x} UNRESOLVED")
            continue
        relsec, reltype, symname, addend = relocation
        raw_word = read_u32(raw, elf, slot)
        value_names = [name for name, (value, _size, _kind) in symbols.items()
                       if value == raw_word]
        print(f"{literal:#010x} disp={displacement:+#x} slot={slot:#010x} "
              f"{relsec} type={reltype} sym={symname or '-'} addend={addend} "
              f"A={raw_word:#010x} target={','.join(value_names) or hex(raw_word)}")


def map_load_segments(uc: Uc, elf: ELFFile, bias: int) -> list[tuple[int, int, int]]:
    pages: set[int] = set()
    segments: list[tuple[int, bytes, int, int]] = []
    for segment in elf.iter_segments():
        if segment["p_type"] != "PT_LOAD":
            continue
        vaddr = int(segment["p_vaddr"])
        filesz = int(segment["p_filesz"])
        memsz = int(segment["p_memsz"])
        if memsz == 0:
            continue
        start = bias + vaddr
        end = start + memsz
        pages.update(range(start & ~(PAGE_SIZE - 1),
                           (end + PAGE_SIZE - 1) & ~(PAGE_SIZE - 1), PAGE_SIZE))
        segments.append((start, segment.data(), filesz, memsz))
    for page in sorted(pages):
        uc.mem_map(page, PAGE_SIZE)
    for start, data, filesz, _memsz in segments:
        if filesz:
            require(len(data) >= filesz, f"short PT_LOAD data at {start:#x}")
            uc.mem_write(start, data[:filesz])
    return [(start, filesz, memsz) for start, _data, filesz, memsz in segments]


def apply_arm_relative_relocations(uc: Uc, elf: ELFFile, bias: int) -> int:
    count = 0
    for section in elf.iter_sections():
        if not isinstance(section, RelocationSection):
            continue
        for relocation in section.iter_relocations():
            if int(relocation["r_info_type"]) != 23:  # R_ARM_RELATIVE, S=0, B+A.
                continue
            require(int(relocation["r_info_sym"]) == 0,
                    f"R_ARM_RELATIVE has nonzero symbol index at {int(relocation['r_offset']):#x}")
            target = bias + int(relocation["r_offset"])
            addend = int.from_bytes(uc.mem_read(target, 4), "little")
            uc.mem_write(target, ((bias + addend) & 0xFFFFFFFF).to_bytes(4, "little"))
            count += 1
    require(count > 0, "original ELF had no applied R_ARM_RELATIVE relocations")
    return count


def put32(uc: Uc, address: int, value: int) -> None:
    uc.mem_write(address, (value & 0xFFFFFFFF).to_bytes(4, "little"))


def read32(uc: Uc, address: int) -> int:
    return int.from_bytes(uc.mem_read(address, 4), "little")


def write_symbols(uc: Uc, symbols: dict[str, tuple[int, int, str]], bias: int,
                  using_gl2: int, render_target_active: int, seed: int) -> None:
    for index, name in enumerate(GLOBAL_NAMES):
        address, size, _kind = symbols[name]
        word = (0xA5C30000 ^ ((index + 1) * 0x01020305) ^ seed) & 0xFFFFFFFF
        if name == "g_UsingGL2":
            word = using_gl2
        elif name == "g_RenderTargetActive":
            word = render_target_active
        if name == "g_FogCol":
            payload = struct.pack("<4I", word, word ^ 0x00010001,
                                  word ^ 0x00020002, word ^ 0x00030003)
        else:
            payload = word.to_bytes(4, "little")[:size]
        require(len(payload) == size,
                f"fixture size mismatch for {name}: symbol={size}, payload={len(payload)}")
        uc.mem_write(bias + address, payload)


def add_runtime_pages(uc: Uc) -> None:
    uc.mem_map(STACK_BASE, STACK_SIZE)
    uc.mem_map(RETURN_SENTINEL, PAGE_SIZE)
    uc.mem_map(STUB_BASE, PAGE_SIZE)


def install_gl_stubs(uc: Uc, symbols: dict[str, tuple[int, int, str]], bias: int) -> dict[int, str]:
    stub_addresses: dict[int, str] = {}
    bx_lr = (0xE12FFF1E).to_bytes(4, "little")
    for index, name in enumerate(GL_NAMES):
        address = STUB_BASE + index * 0x10
        uc.mem_write(address, bx_lr)
        slot_address, slot_size, _kind = symbols[name]
        require(slot_size == 4, f"GL slot size is not a word: {name}={slot_size}")
        put32(uc, bias + slot_address, address)
        stub_addresses[address] = name
    return stub_addresses


def global_snapshot(uc: Uc, symbols: dict[str, tuple[int, int, str]], bias: int) -> tuple[tuple[str, bytes], ...]:
    result = []
    for name in GLOBAL_NAMES:
        address, size, _kind = symbols[name]
        result.append((name, bytes(uc.mem_read(bias + address, size))))
    return tuple(result)


def expected_gl_names(state: int, value: int, using_gl2: int) -> tuple[str, ...]:
    enable = "FuncPtr_glEnable" if value != 0 else "FuncPtr_glDisable"
    if state == 1:
        return (enable,)
    if state == 3:
        return ("FuncPtr_glShadeModel",) if using_gl2 == 0 else ()
    if state == 4:
        return ("FuncPtr_glDepthMask",)
    if state == 5:
        return (enable,) if using_gl2 == 0 else ()
    if state in (6, 7):
        return ("FuncPtr_glBlendFunc",)
    if state == 8:
        return (("FuncPtr_glDisable",) if value not in (1, 2)
                else ("FuncPtr_glEnable", "FuncPtr_glFrontFace"))
    if state == 9:
        return ("FuncPtr_glDepthFunc",)
    if state in (10, 11):
        return ("FuncPtr_glAlphaFunc",) if using_gl2 == 0 else ()
    if state == 12:
        return (enable,)
    if state == 13:
        return ("FuncPtr_glHint", "FuncPtr_glFogf", enable) if using_gl2 == 0 else ()
    if state == 15:
        return ("FuncPtr_glFogfv",) if using_gl2 == 0 else ()
    if state in (16, 17, 18):
        return ("FuncPtr_glFogf",) if using_gl2 == 0 else ()
    if state == 21:
        return (enable,) if using_gl2 == 0 else ()
    if state == 24:
        return ("FuncPtr_glColorMask",)
    if state == 25:
        return (enable,)
    if state in (26, 27, 28):
        return ("FuncPtr_glStencilOp",)
    if state in (29, 30, 31):
        return ("FuncPtr_glStencilFunc",)
    if state == 32:
        return ("FuncPtr_glStencilMask",)
    return ()


def expected_write_names(state: int) -> set[str]:
    return EXPECTED_WRITES.get(state, set())


def make_cases() -> list[tuple[int, int, int, int]]:
    common = [0, 1, 0x12345678, 0xFFFFFFFF, 0x80000000, 0xA5A5A5A5]
    extras = {
        6: [2, 3, 10, 11, 12],
        7: [2, 3, 10, 11, 12],
        8: [2, 3],
        9: [2, 6, 7, 8],
        10: [0x3F800000, 0x7FC00000],
        11: [0x0204, 0x0207],
        13: [0x00FF0080],
        15: [0x000000FF, 0x0000FF00, 0x00FF0000, 0xFF000000, 0x00FF0080],
        16: [2, 3],
        17: [0x3F800000, 0x7FC00000],
        18: [0x3F800000, 0x7FC00000],
        24: [0x0F, 0x05, 0x0A, 0xFFFF0000],
        26: [2, 3, 8, 9],
        27: [2, 3, 8, 9],
        28: [2, 3, 8, 9],
        29: [2, 6, 7, 8],
        30: [0x7FFFFFFF],
        31: [0x0000000F, 0xFFFFFFFF],
    }
    cases: list[tuple[int, int, int, int]] = []
    for state in range(34):
        values = list(dict.fromkeys(common + extras.get(state, [])))
        for value in values:
            for using_gl2 in (0, 1, 2):
                cases.append((state, value & 0xFFFFFFFF, using_gl2, 1))
            if state == 8:
                for render_target_active in (0, 2):
                    cases.append((state, value & 0xFFFFFFFF, 0, render_target_active))
    require(len(cases) == len(set(cases)), "duplicate test case generated")
    require(len(cases) > 500, f"case matrix unexpectedly small: {len(cases)}")
    return cases


def writable_image_spans(elf: ELFFile, bias: int) -> list[tuple[int, int]]:
    spans = []
    for segment in elf.iter_segments():
        if segment["p_type"] == "PT_LOAD" and (int(segment["p_flags"]) & 2):
            start = bias + int(segment["p_vaddr"])
            spans.append((start, start + int(segment["p_memsz"])))
    return spans


def write_symbol_for_address(address: int, size: int,
                             symbols: dict[str, tuple[int, int, str]], bias: int
                             ) -> str | None:
    for name in GLOBAL_NAMES:
        start = bias + symbols[name][0]
        end = start + symbols[name][1]
        if address < end and start < address + size:
            return name
    return None


def run_call(uc: Uc, entry: int, state: int, value: int, using_gl2: int,
             render_target_active: int,
             symbols: dict[str, tuple[int, int, str]], bias: int,
             stubs: dict[int, str], write_spans: list[tuple[int, int]]
             ) -> tuple[tuple[tuple[str, tuple[object, ...], tuple[tuple[str, bytes], ...]], ...],
                        tuple[tuple[str, bytes], ...], set[str], int | None]:
    write_symbol_names: set[str] = set()
    unexpected_image_writes: list[tuple[int, int, int]] = []
    events: list[tuple[str, tuple[object, ...], tuple[tuple[str, bytes], ...]]] = []
    anchor_value: int | None = None

    def hook_write(machine: Uc, _access: int, address: int, size: int, data: int, _user: object) -> None:
        in_image = any(start <= address < end for start, end in write_spans)
        if not in_image:
            return
        name = write_symbol_for_address(address, size, symbols, bias)
        if name is None:
            unexpected_image_writes.append((address, size, data))
        else:
            write_symbol_names.add(name)

    def hook_code(machine: Uc, address: int, _size: int, _user: object) -> None:
        nonlocal anchor_value
        if bias == ORIGINAL_BIAS and address == bias + ENTRY + 0x14:
            anchor_value = machine.reg_read(UC_ARM_REG_R4)
        name = stubs.get(address)
        if name is None:
            return
        registers = (
            machine.reg_read(UC_ARM_REG_R0),
            machine.reg_read(UC_ARM_REG_R1),
            machine.reg_read(UC_ARM_REG_R2),
            machine.reg_read(UC_ARM_REG_R3),
        )
        arg_count = GL_ARG_COUNTS[name]
        args: tuple[object, ...] = tuple(registers[:arg_count])
        if name == "FuncPtr_glFogfv":
            pointer = registers[1]
            words = struct.unpack("<4I", bytes(machine.mem_read(pointer, 16)))
            args = (registers[0], ("float_words", words))
        events.append((name, args, global_snapshot(machine, symbols, bias)))

    write_hook = uc.hook_add(UC_HOOK_MEM_WRITE, hook_write)
    code_hook = uc.hook_add(UC_HOOK_CODE, hook_code)
    write_symbols(uc, symbols, bias, using_gl2, render_target_active,
                  (state * 0x1021 + value) & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_R0, state & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_R1, value & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, (STACK_BASE + STACK_SIZE - 8) & ~7)
    uc.reg_write(UC_ARM_REG_LR, RETURN_SENTINEL)
    try:
        uc.emu_start(entry, RETURN_SENTINEL, count=100000)
    except Exception as exc:
        fail(f"Unicorn state={state} value=0x{value:08x} g_UsingGL2={using_gl2}: "
             f"{type(exc).__name__}: {exc}")
    finally:
        uc.hook_del(write_hook)
        uc.hook_del(code_hook)
    pc = uc.reg_read(UC_ARM_REG_PC)
    require(pc == RETURN_SENTINEL,
            f"state={state} value=0x{value:08x} did not return: PC={pc:#010x}")
    require(not unexpected_image_writes,
            f"unlisted image writes state={state}: {unexpected_image_writes[:4]}")
    final = global_snapshot(uc, symbols, bias)
    return tuple(events), final, write_symbol_names, anchor_value


def validate_oracle_observation(observation: tuple[
    tuple[tuple[str, tuple[object, ...], tuple[tuple[str, bytes], ...]], ...],
    tuple[tuple[str, bytes], ...], set[str], int | None
], state: int, value: int, using_gl2: int) -> None:
    events, _final, writes, _anchor = observation
    names = tuple(event[0] for event in events)
    expected_names = expected_gl_names(state, value, using_gl2)
    require(names == expected_names,
            f"original GL trace does not fit instruction map state={state} value=0x{value:08x} "
            f"usingGL2={using_gl2}: expected={expected_names}, got={names}")
    expected_writes = expected_write_names(state)
    require(writes == expected_writes,
            f"original state write set mismatch state={state}: expected={sorted(expected_writes)}, "
            f"got={sorted(writes)}")


def compare_observations(expected: tuple[
    tuple[tuple[str, tuple[object, ...], tuple[tuple[str, bytes], ...]], ...],
    tuple[tuple[str, bytes], ...], set[str], int | None
], actual: tuple[
    tuple[tuple[str, tuple[object, ...], tuple[tuple[str, bytes], ...]], ...],
    tuple[tuple[str, bytes], ...], set[str], int | None
], state: int, value: int, using_gl2: int, mode: str) -> None:
    exp_events, exp_final, exp_writes, _exp_anchor = expected
    got_events, got_final, got_writes, _got_anchor = actual
    if exp_events != got_events:
        fail(f"{mode} GL call/snapshot mismatch state={state} value=0x{value:08x} "
             f"g_UsingGL2={using_gl2}: original={exp_events}, candidate={got_events}")
    if exp_final != got_final:
        differences = []
        for (name_a, bytes_a), (name_b, bytes_b) in zip(exp_final, got_final):
            if name_a != name_b or bytes_a != bytes_b:
                differences.append(
                    f"{name_a}: original={bytes_a.hex()} candidate={bytes_b.hex()}"
                )
        fail(f"{mode} final-global mismatch state={state} value=0x{value:08x} "
             f"g_UsingGL2={using_gl2}: {'; '.join(differences)}")
    if exp_writes != got_writes:
        fail(f"{mode} write-set mismatch state={state} value=0x{value:08x}: "
             f"original={sorted(exp_writes)} candidate={sorted(got_writes)}")


def create_machine(elf: ELFFile, bias: int, symbols: dict[str, tuple[int, int, str]],
                   original: bool) -> tuple[Uc, dict[int, str], list[tuple[int, int]]]:
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    map_load_segments(uc, elf, bias)
    if original:
        relocated = apply_arm_relative_relocations(uc, elf, bias)
        print(f"ORIGINAL_R_ARM_RELATIVE_APPLIED={relocated}")
    add_runtime_pages(uc)
    stubs = install_gl_stubs(uc, symbols, bias)
    uc.reg_write(UC_ARM_REG_C1_C0_2, 0x00F00000)
    uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
    return uc, stubs, writable_image_spans(elf, bias)


def make_candidate_machine(path: Path,
                           original_symbols: dict[str, tuple[int, int, str]]) -> tuple[
                               Uc, dict[str, tuple[int, int, str]], dict[int, str], int,
                               list[tuple[int, int]]
                           ]:
    raw = path.read_bytes()
    elf = ELFFile(io.BytesIO(raw))
    require(elf.elfclass == 32 and elf.header["e_machine"] == "EM_ARM",
            f"candidate is not ARM ELF32: class={elf.elfclass}, machine={elf.header['e_machine']}")
    symbols = symbol_tables(elf)
    for name in GLOBAL_NAMES + GL_NAMES:
        require(symbols[name][1] == original_symbols[name][1],
                f"candidate symbol size mismatch {name}: original={original_symbols[name][1]}, "
                f"candidate={symbols[name][1]}")
    uc, stubs, write_spans = create_machine(elf, 0, symbols, False)
    require(TARGET_ENTRY_SYMBOL in symbols,
            f"candidate lacks target entry symbol {TARGET_ENTRY_SYMBOL}")
    entry = symbols[TARGET_ENTRY_SYMBOL][0]
    require(entry != 0, "candidate entry address is zero")
    return uc, symbols, stubs, entry, write_spans


def compile_mode(outdir: Path, mode: str, optimization: list[str]) -> Path:
    clang = shutil.which("clang")
    linker = shutil.which("ld.lld")
    require(clang is not None, "clang not found")
    require(linker is not None, "ld.lld not found")
    common = [
        clang,
        "--target=armv7a-linux-androideabi",
        "-mfloat-abi=softfp",
        "-mfpu=vfpv3",
        "-ffreestanding",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-marm",
        "-fno-pic",
        "-fno-pie",
        "-fno-builtin",
        "-std=c11",
        "-I",
        str(ROOT),
    ]
    objects: list[Path] = []
    for source in (ROOT / "graphics_render_state.c", ROOT / "wl72_grs_a_test.c"):
        obj = outdir / f"{mode}_{source.stem}.o"
        run_command(common + optimization + ["-c", str(source), "-o", str(obj)])
        objects.append(obj)
    candidate = outdir / f"{mode}.elf"
    run_command([
        linker,
        "-m", "armelf_linux_eabi",
        "-e", "graphics_render_state",
        "-Ttext=0x10000",
        "--build-id=none",
        *(str(obj) for obj in objects),
        "-o", str(candidate),
    ])
    digest = sha256(candidate.read_bytes())
    print(f"COMPILED_ARTIFACT mode={mode} path={candidate} sha256={digest}")
    return candidate


def run_selftest() -> None:
    original_raw, original_elf = elf_snapshot()
    original_symbols = symbol_tables(original_elf)
    for name in GLOBAL_NAMES:
        require(original_symbols[name][2] == "STT_OBJECT",
                f"original state binding is not OBJECT: {name} {original_symbols[name]}")
    for name in GL_NAMES:
        require(original_symbols[name][2] == "STT_OBJECT",
                f"original GL slot binding is not OBJECT: {name} {original_symbols[name]}")

    pic_word = read_u32(original_raw, original_elf, PIC_WORD)
    correct_r4 = ORIGINAL_BIAS + 0x17FD34 + 8 + pic_word
    require(correct_r4 == ORIGINAL_BIAS + PIC_R4_AT_ZERO_BIAS,
            f"PIC anchor arithmetic mismatch: {correct_r4:#x}")
    print(f"PIC_ANCHOR_EXPECTED={correct_r4:#010x} (A32 PC is instruction address + 8)")

    tmp_root = os.environ.get("TMPDIR")
    require(tmp_root is not None and tmp_root != "",
            "TMPDIR is unset; refusing to put temporary build outputs elsewhere")
    outdir = Path(tempfile.mkdtemp(prefix="wl72_grs_a_", dir=Path(tmp_root)))
    print(f"TEMP_OUTDIR={outdir}")

    cases = make_cases()
    print(f"UNICORN_CASES={len(cases)} states=0..33 values=0/1/nonzero/masks/enums "
          "g_UsingGL2=0,1,2 and g_RenderTargetActive=0,1,2 for state 8")
    oracle_uc, oracle_stubs, oracle_writable = create_machine(
        original_elf, ORIGINAL_BIAS, original_symbols, True
    )
    oracle_results: dict[tuple[int, int, int, int], tuple[
        tuple[tuple[str, tuple[object, ...], tuple[tuple[str, bytes], ...]], ...],
        tuple[tuple[str, bytes], ...], set[str], int | None
    ]] = {}
    for state, value, using_gl2, render_target_active in cases:
        observation = run_call(
            oracle_uc, ORIGINAL_BIAS + ENTRY, state, value, using_gl2,
            render_target_active, original_symbols, ORIGINAL_BIAS,
            oracle_stubs, oracle_writable,
        )
        validate_oracle_observation(observation, state, value, using_gl2)
        require(observation[3] == correct_r4,
                f"original executed r4 mismatch at cmp: expected={correct_r4:#x}, got={observation[3]}")
        oracle_results[(state, value, using_gl2, render_target_active)] = observation
    print(f"ORIGINAL_UNICORN_PASS calls={len(oracle_results)}")

    modes = (
        ("O0", ["-O0"]),
        ("O2", ["-O2"]),
        ("O2_no_inline", ["-O2", "-fno-inline"]),
    )
    for mode, optimization in modes:
        candidate_path = compile_mode(outdir, mode, optimization)
        candidate_uc, candidate_symbols, candidate_stubs, candidate_entry, candidate_writable = \
            make_candidate_machine(candidate_path, original_symbols)
        for state, value, using_gl2, render_target_active in cases:
            actual = run_call(
                candidate_uc, candidate_entry, state, value, using_gl2,
                render_target_active, candidate_symbols, 0, candidate_stubs, candidate_writable,
            )
            compare_observations(
                oracle_results[(state, value, using_gl2, render_target_active)], actual,
                state, value, using_gl2, mode,
            )
        print(f"PASS_MODE {mode} unicorn_cases={len(cases)}")
    print(f"ALL_PASS modes={len(modes)} cases_per_mode={len(cases)} "
          f"candidate_calls={len(modes) * len(cases)} original_calls={len(cases)}")


if __name__ == "__main__":
    require(Path(sys.executable).resolve() == PYTHON.resolve(),
            f"wrong Python interpreter: {sys.executable}")
    if len(sys.argv) > 1 and sys.argv[1] == "bindings":
        raw, image = elf_snapshot()
        print_bindings(raw, image)
    elif len(sys.argv) == 1 or sys.argv[1] == "selftest":
        run_selftest()
    else:
        fail(f"usage: {sys.argv[0]} [bindings|selftest]")
