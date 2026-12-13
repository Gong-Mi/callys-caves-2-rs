#!/data/data/com.termux/files/usr/bin/python3
"""Build set_sampler_state for ARMv7 and exercise it in Unicorn."""
from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
import shutil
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
    UC_ARM_REG_SP,
)

ROOT = Path(__file__).resolve().parent
PYTHON = Path("/data/data/com.termux/files/usr/bin/python3")
ORACLE = Path("/data/data/com.termux/files/home/cally-oracle/libyoyo.so")
ORACLE_SHA256 = "3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a"
SOURCE = ROOT / "set_sampler_state.c"
DRIVER = ROOT / "wl72_sss_a_test.c"
HEADER = ROOT / "set_sampler_state.h"
RETURN_SENTINEL = 0x7FFF0000
STACK_BASE = 0x70000000
STACK_SIZE = 0x10000
UPDATE_CALLS = "wl72_sss_a_update_calls"
UPDATE_STAGE = "wl72_sss_a_update_stage"
TABLE_NAMES = (
    "g_TextureFilterMag",
    "g_TextureFilterMin",
    "g_TextureWrapModeU",
    "g_TextureWrapModeV",
    "g_TextureFilterMip",
    "g_TextureMinMip",
    "g_TextureMaxMip",
    "g_TextureMipBias",
    "g_TextureMaxAniso",
)
STATE_TABLE = {
    0: "g_TextureFilterMag",
    1: "g_TextureFilterMin",
    2: "g_TextureWrapModeU",
    3: "g_TextureWrapModeV",
    4: "g_TextureFilterMip",
    5: "g_TextureMinMip",
    6: "g_TextureMaxMip",
    7: "g_TextureMipBias",
    8: "g_TextureMaxAniso",
}
NEEDED_SYMBOLS = set(TABLE_NAMES) | {
    "set_sampler_state",
    "update_settings",
    UPDATE_CALLS,
    UPDATE_STAGE,
}


def fail(message: str) -> NoReturn:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def run(cmd: list[str]) -> None:
    print("$ " + " ".join(cmd), flush=True)
    completed = subprocess.run(
        cmd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if completed.stdout:
        print(completed.stdout, end="" if completed.stdout.endswith("\n") else "\n")
    print(f"COMMAND_RC={completed.returncode}")
    if completed.returncode != 0:
        fail(f"command rc={completed.returncode}: {' '.join(cmd)}")


def verify_original() -> None:
    if not ORACLE.is_file():
        fail(f"missing pinned original ELF: {ORACLE}")
    raw = ORACLE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != ORACLE_SHA256:
        fail(f"original ELF sha256 mismatch: expected={ORACLE_SHA256}, got={digest}")
    elf = ELFFile(io.BytesIO(raw))
    if elf.elfclass != 32 or elf.header["e_machine"] != "EM_ARM":
        fail(f"original is not ARM ELF32: class={elf.elfclass}, machine={elf.header['e_machine']}")
    dynsym = elf.get_section_by_name(".dynsym")
    matches = (
        []
        if dynsym is None
        else dynsym.get_symbol_by_name("_ZN8Graphics15SetSamplerStateEi13eSamplerStatej") or []
    )
    if len(matches) != 1:
        fail(f"original target symbol count mismatch: {len(matches)}")
    symbol = matches[0]
    if int(symbol["st_value"]) != 0x1804B0 or int(symbol["st_size"]) != 260:
        fail(
            "original target identity mismatch: "
            f"va=0x{int(symbol['st_value']):x}, size={int(symbol['st_size'])}"
        )
    print(f"PINNED_ORIGINAL sha256={digest} abi=ARMv7-ELF32 target=0x1804b0+260")


def compile_one(outdir: Path, opt_name: str, opt_flags: list[str]) -> Path:
    clang = shutil.which("clang")
    lld = shutil.which("ld.lld")
    if clang is None:
        fail("clang not found on PATH")
    if lld is None:
        fail("ld.lld not found on PATH")

    common = [
        clang,
        "--target=armv7a-linux-androideabi",
        "-mfloat-abi=softfp",
        "-mfpu=vfpv3",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-marm",
        "-fno-pic",
        "-fno-pie",
        "-ffreestanding",
        "-fno-builtin",
        "-std=c11",
        "-I",
        str(ROOT),
    ]
    objects: list[Path] = []
    for source in (SOURCE, DRIVER):
        obj = outdir / f"{opt_name}_{source.stem}.o"
        run(common + opt_flags + ["-c", str(source), "-o", str(obj)])
        objects.append(obj)

    elf_path = outdir / f"{opt_name}.elf"
    link = [
        lld,
        "-m",
        "armelf_linux_eabi",
        "-e",
        "set_sampler_state",
        "-Ttext=0x10000",
        "--build-id=none",
        *(str(obj) for obj in objects),
        "-o",
        str(elf_path),
    ]
    run(link)
    digest = hashlib.sha256(elf_path.read_bytes()).hexdigest()
    print(f"ARTIFACT {opt_name} path={elf_path} sha256={digest}")
    return elf_path


def get_symbols(elf: ELFFile) -> dict[str, int]:
    symbols: dict[str, int] = {}
    for section_name in (".symtab", ".dynsym"):
        section = elf.get_section_by_name(section_name)
        if section is None:
            continue
        for symbol in section.iter_symbols():
            if symbol.name in NEEDED_SYMBOLS:
                value = int(symbol["st_value"])
                if value:
                    symbols[symbol.name] = value
    missing = sorted(NEEDED_SYMBOLS - set(symbols))
    if missing:
        fail(f"candidate ELF missing symbols: {missing}")
    return symbols


def load_elf(uc: Uc, path: Path) -> dict[str, int]:
    raw = path.read_bytes()
    elf = ELFFile(io.BytesIO(raw))
    if elf.elfclass != 32 or elf.header["e_machine"] != "EM_ARM":
        fail(f"candidate is not ARM ELF32: class={elf.elfclass}, machine={elf.header['e_machine']}")
    symbols = get_symbols(elf)
    page_size = 0x1000
    pages: set[int] = set()
    loads: list[tuple[int, bytes, int, int]] = []
    for segment in elf.iter_segments():
        if segment["p_type"] != "PT_LOAD":
            continue
        start = int(segment["p_vaddr"])
        memsz = int(segment["p_memsz"])
        if memsz == 0:
            continue
        end = start + memsz
        first = start & ~(page_size - 1)
        last = (end + page_size - 1) & ~(page_size - 1)
        pages.update(range(first, last, page_size))
        payload = bytes(segment.data())
        loads.append((start, payload, int(segment["p_filesz"]), memsz))
    for page in sorted(pages):
        uc.mem_map(page, page_size)
    for start, payload, filesz, _memsz in loads:
        uc.mem_write(start, payload[:filesz])
    uc.mem_map(STACK_BASE, STACK_SIZE)
    uc.mem_map(RETURN_SENTINEL, 0x1000)
    return symbols


def put32(uc: Uc, address: int, value: int) -> None:
    uc.mem_write(address, (value & 0xFFFFFFFF).to_bytes(4, "little"))


def read32(uc: Uc, address: int) -> int:
    return int.from_bytes(uc.mem_read(address, 4), "little")


def seeded_tables() -> dict[str, list[int]]:
    result: dict[str, list[int]] = {}
    for table_index, name in enumerate(TABLE_NAMES):
        result[name] = [
            (0x51000000 | (table_index << 12) | (slot << 4) | table_index)
            & 0xFFFFFFFF
            for slot in range(8)
        ]
    return result


def make_cases() -> list[dict[str, int | str]]:
    cases: list[dict[str, int | str]] = []
    float_bits = (0x7FC00000, 0x80000000)
    default_states = (9, 0x80000000, 0xFFFFFFFF)

    for stage in (0, 7, 8):
        for state in range(9):
            values = (
                float_bits
                if state in (5, 6, 7)
                else ((0xA5C00000 | (stage << 8) | state),)
            )
            for value in values:
                suffix = f"_{value:08x}" if state in (5, 6, 7) else ""
                cases.append(
                    {
                        "name": f"valid_stage{stage}_state{state}{suffix}",
                        "stage": stage,
                        "state": state,
                        "value": value,
                    }
                )
        for state in default_states:
            cases.append(
                {
                    "name": f"default_stage{stage}_state{state:08x}",
                    "stage": stage,
                    "state": state,
                    "value": 0xDEADBEEF,
                }
            )

    for stage, stage_name in (
        (9, "9"),
        (0xFFFFFFFF, "minus1"),
        (0x80000000, "80000000"),
    ):
        for state in (*range(9), *default_states):
            cases.append(
                {
                    "name": f"invalid_stage{stage_name}_state{state:08x}",
                    "stage": stage,
                    "state": state,
                    "value": 0xC001D00D,
                }
            )

    if len(cases) != 81:
        fail(f"internal case matrix size mismatch: expected 81, got {len(cases)}")
    return cases


def run_case(elf_path: Path, case: dict[str, int | str]) -> None:
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    symbols = load_elf(uc, elf_path)

    initial = seeded_tables()
    for table_name, words in initial.items():
        base = symbols[table_name]
        for index, word in enumerate(words):
            put32(uc, base + 4 * index, word)

    stage = int(case["stage"])
    state = int(case["state"])
    value = int(case["value"])
    stage_bits = stage & 0xFFFFFFFF
    expected_tables = {name: words[:] for name, words in initial.items()}
    valid_stage = stage_bits <= 8
    if valid_stage and stage_bits < 8 and state in STATE_TABLE:
        expected_tables[STATE_TABLE[state]][stage_bits] = value & 0xFFFFFFFF
    if stage_bits == 8 and state in STATE_TABLE:
        # Original stage==8 store lands at table+0x20, which in this driver's
        # link layout may alias the next table's slot 0.
        for other_name in TABLE_NAMES:
            if (other_name != STATE_TABLE[state] and
                    symbols[other_name] == symbols[STATE_TABLE[state]] + 32):
                expected_tables[other_name][0] = value & 0xFFFFFFFF

    no_update_stage = 0xDEADC0DE
    adjacent_before = {}
    if stage_bits == 8 and state in STATE_TABLE:
        adjacent_before[STATE_TABLE[state]] = read32(uc, symbols[STATE_TABLE[state]] + 32)
    put32(uc, symbols[UPDATE_CALLS], 0)
    put32(uc, symbols[UPDATE_STAGE], no_update_stage)

    returned = False

    def hook(machine: Uc, address: int, _size: int, _user: object) -> None:
        nonlocal returned
        if address == RETURN_SENTINEL:
            returned = True
            machine.emu_stop()

    uc.hook_add(UC_HOOK_CODE, hook)
    uc.reg_write(UC_ARM_REG_R0, stage_bits)
    uc.reg_write(UC_ARM_REG_R1, state & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_R2, value & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, (STACK_BASE + STACK_SIZE - 8) & ~7)
    uc.reg_write(UC_ARM_REG_LR, RETURN_SENTINEL)
    try:
        uc.emu_start(symbols["set_sampler_state"], RETURN_SENTINEL + 4, count=10000)
    except Exception as exc:
        fail(f"{case['name']}: Unicorn error: {type(exc).__name__}: {exc}")
    if not returned:
        pc = uc.reg_read(UC_ARM_REG_PC)
        fail(f"{case['name']}: failed to return to sentinel; PC=0x{pc:08x}")

    actual_tables: dict[str, list[int]] = {}
    for table_name in TABLE_NAMES:
        base = symbols[table_name]
        actual_tables[table_name] = [read32(uc, base + 4 * index) for index in range(8)]
    if actual_tables != expected_tables:
        differences = []
        for table_name in TABLE_NAMES:
            for index, (actual, expected) in enumerate(
                zip(actual_tables[table_name], expected_tables[table_name])
            ):
                if actual != expected:
                    differences.append(
                        f"{table_name}[{index}] expected=0x{expected:08x} got=0x{actual:08x}"
                    )
        fail(f"{case['name']}: table mismatch: {'; '.join(differences)}")
    for table_name, before_word in adjacent_before.items():
        after_word = read32(uc, symbols[table_name] + 32)
        if after_word != (value & 0xFFFFFFFF):
            fail(f"{case['name']}: stage==8 adjacent store at {table_name}+0x20 "
                 f"expected=0x{value & 0xFFFFFFFF:08x} got=0x{after_word:08x} (before=0x{before_word:08x})")

    expected_calls = 1 if valid_stage else 0
    expected_stage = stage_bits if valid_stage else no_update_stage
    actual_calls = read32(uc, symbols[UPDATE_CALLS])
    actual_stage = read32(uc, symbols[UPDATE_STAGE])
    if (actual_calls, actual_stage) != (expected_calls, expected_stage):
        fail(
            f"{case['name']}: update_settings expected calls/stage="
            f"({expected_calls},0x{expected_stage:08x}), got "
            f"({actual_calls},0x{actual_stage:08x})"
        )


def main() -> None:
    if Path(sys.executable).resolve() != PYTHON.resolve():
        fail(f"wrong Python interpreter: {sys.executable}")
    for path in (SOURCE, DRIVER, HEADER):
        if not path.is_file():
            fail(f"missing input: {path}")
    verify_original()

    tmp_root = os.environ.get("TMPDIR")
    if not tmp_root:
        fail("TMPDIR is not set; refusing to write build artifacts elsewhere")
    outdir = Path(tempfile.mkdtemp(prefix="wl72_sss_a_", dir=Path(tmp_root)))
    print(f"OUTDIR {outdir}")

    modes = (
        ("O0", ["-O0"]),
        ("O2", ["-O2"]),
        ("O2_no_inline", ["-O2", "-fno-inline"]),
    )
    cases = make_cases()
    for opt_name, opt_flags in modes:
        elf_path = compile_one(outdir, opt_name, opt_flags)
        for case in cases:
            run_case(elf_path, case)
        print(f"PASS_MODE {opt_name} unicorn_cases={len(cases)}")
    print(f"ALL PASS modes={len(modes)} cases_per_mode={len(cases)} total_calls={len(modes) * len(cases)}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        print(f"FAIL: unexpected {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
