#!/data/data/com.termux/files/usr/bin/python3
"""Compile and execute the current texture-settings C entry on ARMv7 Unicorn."""
import hashlib
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import unicorn as u
from elftools.elf.elffile import ELFFile
from unicorn import arm_const as a

BASE = Path(__file__).resolve().parent
PYTHON = "/data/data/com.termux/files/usr/bin/python3"
STOP = 0x00B00000
STACK = 0x00A01000


def require(condition, message):
    if not condition:
        print("FAIL: " + str(message), file=sys.stderr)
        sys.exit(1)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def compile_c(out, opt_flags):
    clang = "clang"
    command = [
        clang,
        "--target=armv7a-linux-androideabi",
        "-mfloat-abi=softfp",
        "-mfpu=vfpv3",
        *opt_flags,
        "-std=c11",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-stack-protector",
        "-fno-unwind-tables",
        "-fno-asynchronous-unwind-tables",
        "-fno-pic",
        "-fno-pie",
        "-nostdlib",
        "-static",
        "-Wl,-Ttext=0x900000",
        "-Wl,-e,_start",
        "-Wl,--build-id=none",
        "-I",
        str(BASE),
        str(BASE / "current_settings.c"),
        str(BASE / "wl72_cs_a_test.c"),
        "-o",
        str(out),
    ]
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    print("COMPILE_CMD=" + shlex.join(command))
    print("COMPILE_RC=" + str(result.returncode))
    require(result.returncode == 0,
            "compile failed: " + result.stdout + result.stderr)
    if result.stdout:
        print("COMPILE_STDOUT=" + result.stdout.rstrip())
    if result.stderr:
        print("COMPILE_STDERR=" + result.stderr.rstrip())
    data = out.read_bytes()
    elf = ELFFile(io.BytesIO(data))
    require(elf.elfclass == 32, "output is not ELF32")
    require(elf["e_machine"] == "EM_ARM", "output is not EM_ARM")
    require(elf["e_type"] == "ET_EXEC", "output is not ET_EXEC")
    require(not any(seg["p_type"] in ("PT_INTERP", "PT_DYNAMIC")
                    for seg in elf.iter_segments()),
            "output unexpectedly requires a dynamic loader")
    symtab = elf.get_section_by_name(".symtab")
    require(symtab is not None, "missing .symtab")
    starts = symtab.get_symbol_by_name("_start")
    tests = symtab.get_symbol_by_name("wl72_cs_a_test_main")
    settings = symtab.get_symbol_by_name("settings")
    require(starts and starts[0]["st_value"] == elf["e_entry"],
            "ELF entry is not the test driver's _start")
    require(tests and tests[0]["st_size"] > 0,
            "real test_main body is missing")
    require(settings and settings[0]["st_size"] > 0,
            "current_settings.c settings() body is not linked")
    return data, sha256(data)


def emulate(data):
    elf = ELFFile(io.BytesIO(data))
    vm = u.Uc(u.UC_ARCH_ARM, u.UC_MODE_ARM)
    vm.ctl_set_cpu_model(a.UC_CPU_ARM_CORTEX_A15)
    vm.reg_write(a.UC_ARM_REG_C1_C0_2, 0xF00000)
    vm.reg_write(a.UC_ARM_REG_FPEXC, 0x40000000)
    mapped = set()

    def reserve(va, size):
        first = va & ~4095
        last = (va + max(size, 1) + 4095) & ~4095
        for page in range(first, last, 4096):
            if page not in mapped:
                vm.mem_map(page, 4096)
                mapped.add(page)

    for segment in elf.iter_segments():
        if segment["p_type"] == "PT_LOAD":
            reserve(segment["p_vaddr"], segment["p_memsz"])
            payload = segment.data()
            if payload:
                vm.mem_write(segment["p_vaddr"], payload)
    reserve(STOP, 8)
    reserve(STACK - 0x1000, 0x2000)
    vm.reg_write(a.UC_ARM_REG_SP, STACK)
    vm.reg_write(a.UC_ARM_REG_LR, STOP)
    vm.emu_start(elf["e_entry"], STOP, count=2000000)
    pc = vm.reg_read(a.UC_ARM_REG_PC)
    require(pc == STOP, "ARM test driver did not return to stop sentinel: " + hex(pc))
    return vm.reg_read(a.UC_ARM_REG_R0)


def main():
    require(sys.executable == PYTHON,
            "wrong interpreter: " + sys.executable)
    require(os.path.isfile(BASE / "current_settings.c"), "missing implementation")
    require(os.path.isfile(BASE / "wl72_cs_a_test.c"), "missing test driver")
    tmpdir = os.environ.get("TMPDIR")
    require(tmpdir and os.path.isdir(tmpdir),
            "TMPDIR must be an existing directory for wl72_cs_a_* artifacts")
    configurations = [
        ("O0", ["-O0"]),
        ("O2", ["-O2"]),
        ("O2-no-inline", ["-O2", "-fno-inline"]),
    ]
    results = []
    with tempfile.TemporaryDirectory(prefix="wl72_cs_a_", dir=tmpdir) as temp:
        outdir = Path(temp)
        for name, flags in configurations:
            artifact = outdir / ("wl72_cs_a_" + name + ".arm")
            data, digest = compile_c(artifact, flags)
            driver_rc = emulate(data)
            print("DRIVER_RC=" + str(driver_rc) + " CONFIG=" + name)
            require(driver_rc == 0,
                    "C assertion failure code " + str(driver_rc) +
                    " in configuration " + name)
            results.append({
                "configuration": name,
                "compile_exit_code": 0,
                "driver_exit_code": driver_rc,
                "artifact_sha256": digest,
                "artifact_bytes": len(data),
                "execution": "Unicorn ARMv7 Cortex-A15, real settings() call",
            })
    print(json.dumps({
        "status": "PASS",
        "interpreter": sys.executable,
        "compile_target": "armv7a-linux-androideabi",
        "flags_common": ["-mfloat-abi=softfp", "-mfpu=vfpv3", "-Wall", "-Wextra", "-Werror"],
        "matrix_entries": 9,
        "vfp_bias_cases": 9,
        "active_texture_callback_rereads": "MAG->MIN/mip filter->bias->aniso->LOD_MIN->LOD_MAX",
        "results": results,
        "scope": "Synthetic callback/global-state harness; no original ELF execution or live GL driver.",
    }, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        print("FAIL: " + type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        sys.exit(1)
