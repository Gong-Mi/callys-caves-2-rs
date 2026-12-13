#!/data/data/com.termux/files/usr/bin/python3
"""Compile and execute UpdateCurrentTextureSettings candidates in Unicorn ARMv7."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

ROOT = Path(__file__).resolve().parent
PYTHON = Path("/data/data/com.termux/files/usr/bin/python3")
CLANG = shutil.which("clang")
SOURCE = ROOT / "update_current_settings.c"
DRIVER = ROOT / "wl72_ucs_a_test.c"
HEADER = ROOT / "update_current_settings.h"
RETURN_SENTINEL = 0x7FFF0000
STACK_BASE = 0x70000000
STACK_SIZE = 0x10000
NONNULL = 0x12345678

GLOBALS = (
    "g_UsingGL2",
    "g_CurrActiveTexture",
    "_pLastActualTexture",
    "_pLastTexture",
    "wl72_ucs_a_settings_calls",
    "wl72_ucs_a_active_calls",
    "wl72_ucs_a_active_arg",
    "wl72_ucs_a_mutate_gl2_first_settings",
    "wl72_ucs_a_gl2_after_first_settings",
    "wl72_ucs_a_mutate_active_stage",
    "wl72_ucs_a_active_stage_after_callback",
)


def ptrs(*slots: int) -> list[int]:
    values = [NONNULL] * 8
    for index in slots:
        values[index] = 0
    return values


# Expectations are independent, explicit results for each named input.
CASES = [
    dict(name="gl2_2_equal_immediate_return", mode=2, stage=3, current=3,
         slots=ptrs(), slot0=True, actual=True, expect=(0, 0, 3, 2, 0)),
    dict(name="gl2_2_unequal_immediate_return", mode=2, stage=3, current=1,
         slots=ptrs(), slot0=False, actual=False, expect=(0, 0, 1, 2, 0)),
    dict(name="gl2_1_equal_slot_present", mode=1, stage=2, current=2,
         slots=ptrs(), slot0=False, actual=False, expect=(1, 0, 2, 1, 0)),
    dict(name="gl2_1_equal_slot_null", mode=1, stage=2, current=2,
         slots=ptrs(2), slot0=True, actual=True, expect=(0, 0, 2, 1, 0)),
    dict(name="gl2_1_boundary_stage_0", mode=1, stage=0, current=0,
         slots=ptrs(), slot0=True, actual=False, expect=(1, 0, 0, 1, 0)),
    dict(name="gl2_1_stage_1", mode=1, stage=1, current=1,
         slots=ptrs(), slot0=False, actual=False, expect=(1, 0, 1, 1, 0)),
    dict(name="gl2_1_stage_5", mode=1, stage=5, current=5,
         slots=ptrs(), slot0=False, actual=False, expect=(1, 0, 5, 1, 0)),
    dict(name="gl2_1_stage_6", mode=1, stage=6, current=6,
         slots=ptrs(), slot0=False, actual=False, expect=(1, 0, 6, 1, 0)),
    dict(name="gl2_1_boundary_stage_7_mutates_to_0", mode=1, stage=7, current=0,
         slots=ptrs(7), slot0=True, actual=False, mutate_active=0,
         expect=(1, 1, 0, 1, 0)),
    dict(name="gl2_1_switch_no_callback_mutation", mode=1, stage=2, current=1,
         slots=ptrs(), slot0=False, actual=True, expect=(1, 1, 2, 1, 0)),
    dict(name="gl2_1_switch_requested_slot_null", mode=1, stage=2, current=1,
         slots=ptrs(2), slot0=True, actual=False, expect=(0, 1, 2, 1, 0)),
    # slot0 x callback-selected stage are crossed; old requested slot is opposite.
    dict(name="gl2_1_new_stage_null_slot0_null_old_present", mode=1, stage=2, current=1,
         slots=ptrs(5), slot0=False, actual=True, mutate_active=5,
         expect=(0, 1, 5, 1, 0)),
    dict(name="gl2_1_new_stage_present_slot0_null_old_null", mode=1, stage=2, current=1,
         slots=ptrs(2), slot0=False, actual=True, mutate_active=5,
         expect=(1, 1, 5, 1, 0)),
    dict(name="gl2_1_new_stage_null_slot0_present_old_present", mode=1, stage=2, current=1,
         slots=ptrs(5), slot0=True, actual=False, mutate_active=5,
         expect=(0, 1, 5, 1, 0)),
    dict(name="gl2_1_new_stage_present_slot0_present_old_null", mode=1, stage=2, current=1,
         slots=ptrs(2), slot0=True, actual=False, mutate_active=5,
         expect=(1, 1, 5, 1, 0)),
    # GL2==0 precondition matrix: slot0 and actual texture are independent.
    dict(name="gl2_0_slot0_null_actual_null", mode=0, stage=2, current=2,
         slots=ptrs(0), slot0=False, actual=False, expect=(0, 0, 2, 0, 0)),
    dict(name="gl2_0_slot0_null_actual_present", mode=0, stage=2, current=2,
         slots=ptrs(0), slot0=False, actual=True, expect=(0, 0, 2, 0, 0)),
    dict(name="gl2_0_slot0_present_actual_null", mode=0, stage=2, current=2,
         slots=ptrs(), slot0=True, actual=False, expect=(0, 0, 2, 0, 0)),
    dict(name="gl2_0_both_preconditions_present_no_mutation", mode=0, stage=2, current=2,
         slots=ptrs(), slot0=True, actual=True, expect=(1, 0, 2, 0, 0)),
    # First settings() changes mode: 1 must proceed; 0/2 must return after re-read.
    dict(name="gl2_0_settings_changes_to_1_equal_present", mode=0, stage=2, current=2,
         slots=ptrs(), slot0=True, actual=True, set_gl2=1, expect=(2, 0, 2, 1, 0)),
    dict(name="gl2_0_settings_changes_to_1_equal_slot_null", mode=0, stage=2, current=2,
         slots=ptrs(2), slot0=True, actual=True, set_gl2=1, expect=(1, 0, 2, 1, 0)),
    dict(name="gl2_0_settings_changes_to_0", mode=0, stage=2, current=2,
         slots=ptrs(), slot0=True, actual=True, set_gl2=0, expect=(1, 0, 2, 0, 0)),
    dict(name="gl2_0_settings_changes_to_2", mode=0, stage=2, current=2,
         slots=ptrs(), slot0=True, actual=True, set_gl2=2, expect=(1, 0, 2, 2, 0)),
    dict(name="gl2_0_mode_change_switches_then_reads_new_stage", mode=0, stage=2, current=1,
         slots=ptrs(2), slot0=True, actual=True, set_gl2=1, mutate_active=5,
         expect=(2, 1, 5, 1, 0)),
    dict(name="gl2_0_mode_change_old_slot_present_new_stage_null", mode=0, stage=2, current=1,
         slots=ptrs(5), slot0=True, actual=True, set_gl2=1, mutate_active=5,
         expect=(1, 1, 5, 1, 0)),
    # The final settings() has no post-call mode check in the target.
    dict(name="gl2_1_final_settings_changes_mode", mode=1, stage=4, current=4,
         slots=ptrs(), slot0=True, actual=False, set_gl2=0, expect=(1, 0, 4, 0, 0)),
]


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def compile_one(outdir: Path, opt_name: str, opt_flags: list[str],
               source_path: Path = SOURCE) -> Path:
    if CLANG is None:
        fail("clang not found on PATH")
    common = [CLANG, "--target=armv7a-linux-androideabi", "-mfloat-abi=softfp",
              "-mfpu=vfpv3", "-Wall", "-Wextra", "-Werror", "-marm",
              "-fno-pic", "-fno-pie", "-ffreestanding", "-I", str(ROOT)]
    objects = []
    for source in (source_path, DRIVER):
        obj = outdir / f"{opt_name}_{source.stem}.o"
        cmd = common + opt_flags + ["-c", str(source), "-o", str(obj)]
        run(cmd)
        objects.append(obj)
    elf = outdir / f"{opt_name}.elf"
    lld = shutil.which("ld.lld")
    if lld is None:
        fail("ld.lld not found on PATH")
    link = [lld, "-m", "armelf_linux_eabi", "-e", "update_settings",
            "-Ttext=0x10000", "--build-id=none", *(str(x) for x in objects),
            "-o", str(elf)]

    run(link)
    digest = hashlib.sha256(elf.read_bytes()).hexdigest()
    print(f"ARTIFACT {opt_name} {elf} sha256={digest}")
    return elf


def run(cmd: list[str]) -> None:
    print("$ " + " ".join(cmd), flush=True)
    completed = subprocess.run(cmd, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, check=False)
    if completed.stdout:
        print(completed.stdout, end="" if completed.stdout.endswith("\n") else "\n")
    if completed.returncode != 0:
        fail(f"command rc={completed.returncode}: {' '.join(cmd)}")


def get_symbols(elf: ELFFile) -> dict[str, int]:
    result: dict[str, int] = {}
    for section_name in (".symtab", ".dynsym"):
        section = elf.get_section_by_name(section_name)
        if section is None:
            continue
        for symbol in section.iter_symbols():
            if symbol.name in GLOBALS or symbol.name == "update_settings":
                value = int(symbol["st_value"])
                if value:
                    result[symbol.name] = value
    missing = sorted(set(GLOBALS + ("update_settings",)) - set(result))
    if missing:
        fail(f"ELF missing symbols: {missing}")
    return result


def load_elf(uc: Uc, path: Path) -> tuple[int, dict[str, int]]:
    with path.open("rb") as stream:
        elf = ELFFile(stream)
        if elf.elfclass != 32 or elf.header["e_machine"] != "EM_ARM":
            fail(f"not ARM ELF32: class={elf.elfclass}, machine={elf.header['e_machine']}")
        symbols = get_symbols(elf)
        page_size = 0x1000
        pages: set[int] = set()
        loads = []
        for seg in elf.iter_segments():
            if seg["p_type"] != "PT_LOAD":
                continue
            start = int(seg["p_vaddr"])
            memsz = int(seg["p_memsz"])
            if memsz == 0:
                continue
            end = start + memsz
            first = start & ~(page_size - 1)
            last = (end + page_size - 1) & ~(page_size - 1)
            pages.update(range(first, last, page_size))
            loads.append((start, bytes(seg.data()), int(seg["p_filesz"]), memsz))
        for page in sorted(pages):
            uc.mem_map(page, page_size)
        for start, payload, filesz, _ in loads:
            uc.mem_write(start, payload[:filesz])
        uc.mem_map(STACK_BASE, STACK_SIZE)
        uc.mem_map(RETURN_SENTINEL, 0x1000)
        return symbols["update_settings"], symbols


def run_case(elf_path: Path, case: dict[str, object],
             expect_mismatch: bool = False) -> None:
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    entry, symbols = load_elf(uc, elf_path)

    def put32(name: str, value: int) -> None:
        uc.mem_write(symbols[name], int(value & 0xFFFFFFFF).to_bytes(4, "little"))

    def read32(name: str) -> int:
        return int.from_bytes(uc.mem_read(symbols[name], 4), "little")

    put32("g_UsingGL2", int(case["mode"]))
    put32("g_CurrActiveTexture", int(case["current"]))
    put32("_pLastActualTexture", NONNULL if bool(case["actual"]) else 0)
    slot_address = symbols["_pLastTexture"]
    for i, value in enumerate(case["slots"]):
        uc.mem_write(slot_address + 4 * i, int(value).to_bytes(4, "little"))
    # slot0 is specified separately from slots[] to make the precheck axis explicit.
    put_slot0 = NONNULL if bool(case["slot0"]) else 0
    uc.mem_write(slot_address, put_slot0.to_bytes(4, "little"))
    put32("wl72_ucs_a_settings_calls", 0)
    put32("wl72_ucs_a_active_calls", 0)
    put32("wl72_ucs_a_active_arg", 0)
    put32("wl72_ucs_a_mutate_gl2_first_settings", 1 if "set_gl2" in case else 0)
    put32("wl72_ucs_a_gl2_after_first_settings", int(case.get("set_gl2", 0)))
    put32("wl72_ucs_a_mutate_active_stage", 1 if "mutate_active" in case else 0)
    put32("wl72_ucs_a_active_stage_after_callback", int(case.get("mutate_active", 0)))

    returned = False

    def hook(machine: Uc, address: int, size: int, _user: object) -> None:
        nonlocal returned
        if address == RETURN_SENTINEL:
            returned = True
            machine.emu_stop()

    uc.hook_add(UC_HOOK_CODE, hook)
    uc.reg_write(UC_ARM_REG_R0, int(case["stage"]) & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, (STACK_BASE + STACK_SIZE - 8) & ~7)
    uc.reg_write(UC_ARM_REG_LR, RETURN_SENTINEL)
    try:
        uc.emu_start(entry, RETURN_SENTINEL + 4, count=10000)
    except Exception as exc:  # Unicorn errors are test failures, not expected semantic outcomes.
        fail(f"{case['name']}: Unicorn execution error: {type(exc).__name__}: {exc}")
    if not returned:
        fail(f"{case['name']}: did not return to sentinel (PC=0x{uc.reg_read(UC_ARM_REG_PC):08x})")

    actual = (read32("wl72_ucs_a_settings_calls"),
              read32("wl72_ucs_a_active_calls"),
              read32("g_CurrActiveTexture"),
              read32("g_UsingGL2"),
              read32("wl72_ucs_a_active_arg"))
    expected = tuple(int(value) for value in case["expect"])
    expected_arg = ((int(case["stage"]) + 0x84C0) & 0xFFFFFFFF) if expected[1] else 0
    expected = expected[:4] + (expected_arg,)
    if actual != expected:
        if expect_mismatch:
            if actual[0] == expected[0] or actual[1:] != expected[1:]:
                fail(f"{case['name']}: negative control failed on unintended channels: {actual}")
            print(f"EXPECTED_RED {case['name']} settings_calls expected={expected[0]} got={actual[0]}")
            return
        fail(f"{case['name']}: expected calls/current/mode/arg={expected}, got {actual}")
    if expect_mismatch:
        fail(f"{case['name']}: semantic mutation unexpectedly matched")
    print(f"PASS {case['name']}")


def main() -> None:
    if Path(sys.executable).resolve() != PYTHON.resolve():
        fail(f"wrong Python interpreter: {sys.executable}")
    for path in (SOURCE, DRIVER, HEADER):
        if not path.is_file():
            fail(f"missing input: {path}")
    tmp_root = os.environ.get("TMPDIR")
    if not tmp_root:
        fail("TMPDIR is not set; refusing to place build products elsewhere")
    base = Path(tmp_root)
    base.mkdir(parents=True, exist_ok=True)
    outdir = Path(tempfile.mkdtemp(prefix="wl72_ucs_a_", dir=base))
    print(f"OUTDIR {outdir}")
    modes = [("O0", ["-O0"]), ("O2", ["-O2"]), ("O2_no_inline", ["-O2", "-fno-inline"])]
    count = 0
    for opt_name, opt_flags in modes:
        elf = compile_one(outdir, opt_name, opt_flags)
        for case in CASES:
            run_case(elf, case)
            count += 1
        print(f"PASS_MODE {opt_name} cases={len(CASES)}")
    source_text = SOURCE.read_text()
    reload_statement = "        requested_stage = g_CurrActiveTexture;\n"
    if source_text.count(reload_statement) != 1:
        fail("stale-stage negative-control anchor is not unique")
    mutant_source = outdir / "wl72_ucs_a_stale_stage_mutant.c"
    mutant_source.write_text(source_text.replace(
        reload_statement, "        /* mutant: retain pre-callback stage */\n"))
    mutant_elf = compile_one(outdir, "O2_stale_stage_mutant", ["-O2"], mutant_source)
    mutant_case = next(case for case in CASES
                       if case["name"] == "gl2_1_new_stage_present_slot0_null_old_null")
    run_case(mutant_elf, mutant_case, expect_mismatch=True)
    print("PASS_NEGATIVE_CONTROL stale-stage reload mutant detected after normal return")
    print(f"ALL PASS cases={count} modes={len(modes)} negative_controls=1")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        print(f"FAIL: unexpected {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
