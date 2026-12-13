#!/data/data/com.termux/files/usr/bin/python3
"""Execute pinned ARMv7 _SetCurrentTextureSettings in Unicorn and record GL calls.

This is an original-instruction observation arm. It does not import or read any
C translation. Use /data/data/com.termux/files/usr/bin/python3 -B.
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
FUNCTION = 0x180B28
FUNCTION_SIZE = 940

# All values below are link-time VAs of the pinned ARMv7 ET_DYN image.
CURR_STAGE = 0x4A2F20
LAST_TEXTURES = 0x4A2F28
WRAP_U = 0x3F280C
WRAP_V = 0x3F27EC
FILTER_MAG = 0x3F286C
FILTER_MIN = 0x3F284C
FILTER_MIP = 0x3F282C
MAX_ANISO_TABLE = 0x3F27AC
MAX_ANISO = 0x3F26CC
MAX_LOD_BIAS = 0x3F26D0
SUPPORT_ANISO = 0x4A2119
SUPPORT_LOD_BIAS_EXT = 0x4A211A
SUPPORT_LOD_BIAS = 0x4A211B
SUPPORT_MIN_MAX_LOD = 0x4A211C
MIP_BIAS = 0x4A23B0
MIN_MIP = 0x4A23D0
MAX_MIP = 0x3F27CC
PARAMETER_PTR = 0x479BC0
ENV_PTR = 0x479BA0

STOP = 0x02000000
STACK = 0x02100800
TEXTURE_BASE = 0x02300000
PARAM_HOOK = 0x00800000
ENV_HOOK = 0x00800100
PAGE = 0x1000
U32_MASK = 0xFFFFFFFF

STATE_CASES = (
    ("null_texture", None, 0),
    ("nonnull_flags_clear", "object", 0),
    ("flags_bit2_only", "object", 0x04),
    ("flags_bit2_and_bit5", "object", 0x24),
    ("flags_bit5_only", "object", 0x20),
)
SUPPORT_FIELDS = (
    ("lod_bias_ext", SUPPORT_LOD_BIAS_EXT),
    ("lod_bias", SUPPORT_LOD_BIAS),
    ("aniso", SUPPORT_ANISO),
    ("min_max_lod", SUPPORT_MIN_MAX_LOD),
)
PNAME_LABELS = {
    0x2800: "GL_TEXTURE_MAG_FILTER",
    0x2801: "GL_TEXTURE_MIN_FILTER",
    0x2802: "GL_TEXTURE_WRAP_S",
    0x2803: "GL_TEXTURE_WRAP_T",
    0x84FE: "GL_TEXTURE_MAX_ANISOTROPY_EXT",
    0x813A: "GL_TEXTURE_MIN_LOD",
    0x813B: "GL_TEXTURE_MAX_LOD",
    0x8501: "GL_TEXTURE_LOD_BIAS",
}
SYMBOL_PINS = {
    "g_CurrActiveTexture": (CURR_STAGE, 4),
    "_pLastTexture": (LAST_TEXTURES, 32),
    "g_TextureWrapModeU": (WRAP_U, 32),
    "g_TextureWrapModeV": (WRAP_V, 32),
    "g_TextureFilterMag": (FILTER_MAG, 32),
    "g_TextureFilterMin": (FILTER_MIN, 32),
    "g_TextureFilterMip": (FILTER_MIP, 32),
    "g_TextureMaxAniso": (MAX_ANISO_TABLE, 32),
    "g_MaxAniso": (MAX_ANISO, 4),
    "g_MaxLODBias": (MAX_LOD_BIAS, 4),
    "g_SupportAniso": (SUPPORT_ANISO, 1),
    "g_SupportLODBiasExt": (SUPPORT_LOD_BIAS_EXT, 1),
    "g_SupportLODBias": (SUPPORT_LOD_BIAS, 1),
    "g_SupportMinMaxLOD": (SUPPORT_MIN_MAX_LOD, 1),
    "g_TextureMipBias": (MIP_BIAS, 32),
    "g_TextureMinMip": (MIN_MIP, 32),
    "g_TextureMaxMip": (MAX_MIP, 32),
    "FuncPtr_glTexParameterf": (PARAMETER_PTR, 4),
    "FuncPtr_glTexEnvf": (ENV_PTR, 4),
}
GOT_PINS = {
    0x3F0460: 0x4A2F20,
    0x3F0540: 0x4A2F28,
    0x3F0520: WRAP_U,
    0x3F0524: WRAP_V,
    0x3F0514: FILTER_MAG,
    0x3F0518: MAX_ANISO_TABLE,
    0x3F051C: FILTER_MIN,
    0x3F0528: FILTER_MIP,
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def u32(value: int) -> int:
    return value & U32_MASK


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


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
    raise ValueError(f"VA 0x{va:x} not file-backed")


def file_word(raw: bytes, elf: ELFFile, va: int) -> int:
    return struct.unpack_from("<I", raw, va_file_offset(elf, va))[0]


def pin_elf(raw: bytes) -> ELFFile:
    digest = sha256(raw)
    require(digest == PINNED_SHA256, f"pinned ELF SHA-256 mismatch: {digest}")
    elf = ELFFile(io.BytesIO(raw))
    require(elf.elfclass == 32, "expected ELF32")
    require(elf.header["e_machine"] == "EM_ARM", "expected EM_ARM")
    require(elf.little_endian, "expected little-endian ELF")
    symtab = elf.get_section_by_name(".dynsym")
    require(symtab is not None, "missing .dynsym")
    target = symtab.get_symbol_by_name("_Z26_SetCurrentTextureSettingsv") or []
    require(len(target) == 1, "target symbol count")
    symbol = target[0]
    require(int(symbol["st_value"]) == FUNCTION, "target symbol VA")
    require(int(symbol["st_size"]) == FUNCTION_SIZE, "target symbol size")
    require(symbol["st_info"]["bind"] == "STB_WEAK", "target binding")
    for name, (va, size) in SYMBOL_PINS.items():
        found = symtab.get_symbol_by_name(name) or []
        require(len(found) == 1, f"symbol count: {name}")
        got = found[0]
        require((int(got["st_value"]), int(got["st_size"])) == (va, size),
                f"symbol identity: {name}")
    for slot, expected in GOT_PINS.items():
        require(file_word(raw, elf, slot) == expected, f"GOT target at {slot:#x}")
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
        segments.append({"va": va, "filesz": filesz, "memsz": memsz})

    # The image is emulated at its link-time base, so R_ARM_RELATIVE addends
    # stay as link-time VAs. Apply REL entries explicitly from this byte image.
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

    for va, expected in GOT_PINS.items():
        require(struct.unpack("<I", vm.mem_read(va, 4))[0] == expected,
                f"mapped GOT target at {va:#x}")
    for va in (PARAMETER_PTR, ENV_PTR):
        require(struct.unpack("<I", vm.mem_read(va, 4))[0] == 0,
                f"expected BSS function pointer slot at {va:#x}")

    for va in (STOP, TEXTURE_BASE, PARAM_HOOK, ENV_HOOK):
        reserve(vm, mapped, va, PAGE)
    reserve(vm, mapped, STACK - PAGE, PAGE * 3)
    vm.mem_write(PARAM_HOOK, struct.pack("<I", 0xE12FFF1E))  # bx lr
    vm.mem_write(ENV_HOOK, struct.pack("<I", 0xE12FFF1E))
    vm.mem_write(PARAMETER_PTR, struct.pack("<I", PARAM_HOOK))
    vm.mem_write(ENV_PTR, struct.pack("<I", ENV_HOOK))
    return vm, {"segments": segments, "relative_relocations": relative_count,
                "load_bias": 0, "mapped_pages": len(mapped)}


def signed_i32(raw: int) -> int:
    return raw - 0x100000000 if raw & 0x80000000 else raw


def make_spec(
    case_id: str,
    category: str,
    *,
    stage: int = 3,
    texture_state: str = "nonnull_flags_clear",
    flags: int | None = None,
    filters: tuple[int, int, int] = (0, 0, 0),
    supports: tuple[int, int, int, int] = (0, 0, 0, 0),
    texture_max_aniso: int | None = None,
    global_max_aniso: int = 16,
    mip_bias_bits: int | None = None,
    max_lod_bias_bits: int = 0x40400000,
    min_mip_bits: int | None = None,
    max_mip_bits: int | None = None,
    mutate_at: int | None = None,
    mutate_to: int = 6,
) -> dict[str, Any]:
    require(0 <= stage < 8, "stage must be in 0..7")
    require(texture_state in {x[0] for x in STATE_CASES}, "unknown texture state")
    if flags is None:
        _, pointer_kind, default_flags = next(x for x in STATE_CASES if x[0] == texture_state)
        flags = default_flags
    else:
        pointer_kind = None if texture_state == "null_texture" else "object"
    require(len(filters) == 3 and all(x in (0, 1, 2) for x in filters), "filter values")
    require(len(supports) == 4 and all(x in (0, 1) for x in supports), "support bits")
    require(0 <= mutate_to < 8, "mutate target stage must be in 0..7")

    ptrs = [0] * 8
    flags_by_stage = [0] * 8
    object_va = TEXTURE_BASE + stage * 0x100
    if pointer_kind is not None:
        ptrs[stage] = object_va
        flags_by_stage[stage] = u32(flags)

    # Stage entries cycle through legal filter modes, rather than using out-of-domain
    # sentinels: the original later treats these values as table selectors.
    mag = [i % 3 for i in range(8)]
    minf = [(i + 2) % 3 for i in range(8)]
    mip = [i % 3 for i in range(8)]
    mag[stage], minf[stage], mip[stage] = map(int, filters)
    # Wrap modes are small selector values too; alternate them by stage.
    wrap_u = [i % 2 for i in range(8)]
    wrap_v = [(i + 1) % 2 for i in range(8)]
    aniso = [11 + 3 * i for i in range(8)]
    if texture_max_aniso is not None:
        aniso[stage] = u32(texture_max_aniso)
    bias = [f32_bits(0.25 * (i + 1)) for i in range(8)]
    if mip_bias_bits is not None:
        bias[stage] = u32(mip_bias_bits)
    min_mip = [f32_bits(0.5 + i) for i in range(8)]
    max_mip = [f32_bits(2.0 + i) for i in range(8)]
    if min_mip_bits is not None:
        min_mip[stage] = u32(min_mip_bits)
    if max_mip_bits is not None:
        max_mip[stage] = u32(max_mip_bits)

    support_map = {name: int(value) for (name, _), value in zip(SUPPORT_FIELDS, supports)}
    return {
        "case_id": case_id,
        "category": category,
        "stage": stage,
        "texture_state": texture_state,
        "texture_flags": u32(flags),
        "texture_ptrs": ptrs,
        "texture_flags_by_stage": flags_by_stage,
        "wrap_u": wrap_u,
        "wrap_v": wrap_v,
        "filter_mag": mag,
        "filter_min": minf,
        "filter_mip": mip,
        "support": support_map,
        "texture_max_aniso": aniso,
        "global_max_aniso": u32(global_max_aniso),
        "max_lod_bias_bits": u32(max_lod_bias_bits),
        "mip_bias_bits": bias,
        "min_mip_bits": min_mip,
        "max_mip_bits": max_mip,
        "mutate_at": mutate_at,
        "mutate_to": mutate_to,
    }


def input_vector(spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "g_CurrActiveTexture_initial": spec["stage"],
        "_pLastTexture_u32": [hx(x) for x in spec["texture_ptrs"]],
        "texture_flags_u32_by_stage": [hx(x) for x in spec["texture_flags_by_stage"]],
        "texture_state": spec["texture_state"],
        "texture_flags_selected": hx(spec["texture_flags"]),
        "g_TextureWrapModeU_u32": spec["wrap_u"],
        "g_TextureWrapModeV_u32": spec["wrap_v"],
        "g_TextureFilterMag_u32": spec["filter_mag"],
        "g_TextureFilterMin_u32": spec["filter_min"],
        "g_TextureFilterMip_u32": spec["filter_mip"],
        "g_SupportLODBiasExt": spec["support"]["lod_bias_ext"],
        "g_SupportLODBias": spec["support"]["lod_bias"],
        "g_SupportAniso": spec["support"]["aniso"],
        "g_SupportMinMaxLOD": spec["support"]["min_max_lod"],
        "g_TextureMaxAniso_i32": [signed_i32(x) for x in spec["texture_max_aniso"]],
        "g_TextureMaxAniso_bits": [hx(x) for x in spec["texture_max_aniso"]],
        "g_MaxAniso_i32": signed_i32(spec["global_max_aniso"]),
        "g_MaxAniso_bits": hx(spec["global_max_aniso"]),
        "g_MaxLODBias_f32_bits": hx(spec["max_lod_bias_bits"]),
        "g_TextureMipBias_f32_bits": [hx(x) for x in spec["mip_bias_bits"]],
        "g_TextureMinMip_f32_bits": [hx(x) for x in spec["min_mip_bits"]],
        "g_TextureMaxMip_f32_bits": [hx(x) for x in spec["max_mip_bits"]],
        "callback_policy": {
            "mutate_at_gl_seq_1based": spec["mutate_at"],
            "mutate_to_stage": spec["mutate_to"] if spec["mutate_at"] is not None else None,
        },
    }


def write_words(vm: ucmod.Uc, va: int, values: list[int]) -> None:
    vm.mem_write(va, struct.pack("<" + "I" * len(values), *(u32(x) for x in values)))


def read_word(vm: ucmod.Uc, va: int) -> int:
    return struct.unpack("<I", vm.mem_read(va, 4))[0]


def seed_case(vm: ucmod.Uc, spec: dict[str, Any]) -> None:
    stage = spec["stage"]
    write_words(vm, CURR_STAGE, [stage])
    write_words(vm, LAST_TEXTURES, spec["texture_ptrs"])
    write_words(vm, WRAP_U, spec["wrap_u"])
    write_words(vm, WRAP_V, spec["wrap_v"])
    write_words(vm, FILTER_MAG, spec["filter_mag"])
    write_words(vm, FILTER_MIN, spec["filter_min"])
    write_words(vm, FILTER_MIP, spec["filter_mip"])
    write_words(vm, MAX_ANISO_TABLE, spec["texture_max_aniso"])
    write_words(vm, MAX_ANISO, [spec["global_max_aniso"]])
    write_words(vm, MAX_LOD_BIAS, [spec["max_lod_bias_bits"]])
    write_words(vm, MIP_BIAS, spec["mip_bias_bits"])
    write_words(vm, MIN_MIP, spec["min_mip_bits"])
    write_words(vm, MAX_MIP, spec["max_mip_bits"])
    for name, address in SUPPORT_FIELDS:
        vm.mem_write(address, bytes([spec["support"][name] & 0xFF]))
    for index, (ptr, flags) in enumerate(zip(spec["texture_ptrs"], spec["texture_flags_by_stage"])):
        if ptr:
            vm.mem_write(ptr, bytes(0x10))
            vm.mem_write(ptr + 0x10, struct.pack("<I", flags))
    vm.mem_write(STACK - PAGE, bytes(PAGE * 2))
    for i in range(13):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_R{i}"), 0)
    vm.reg_write(arm.UC_ARM_REG_SP, STACK)
    vm.reg_write(arm.UC_ARM_REG_LR, STOP)
    vm.reg_write(arm.UC_ARM_REG_FPSCR, 0)
    vm.reg_write(arm.UC_ARM_REG_FPEXC, 0x40000000)
    for i in range(32):
        vm.reg_write(getattr(arm, f"UC_ARM_REG_D{i}"), 0)


def general_register_snapshot(vm: ucmod.Uc) -> tuple[int, ...]:
    gprs = [vm.reg_read(getattr(arm, f"UC_ARM_REG_R{i}")) for i in range(13)]
    gprs.extend((vm.reg_read(arm.UC_ARM_REG_SP), vm.reg_read(arm.UC_ARM_REG_LR),
                 vm.reg_read(arm.UC_ARM_REG_CPSR), vm.reg_read(arm.UC_ARM_REG_FPSCR),
                 vm.reg_read(arm.UC_ARM_REG_FPEXC)))
    vfp = [vm.reg_read(getattr(arm, f"UC_ARM_REG_D{i}")) for i in range(32)]
    return tuple(gprs + vfp)


def run_case(vm: ucmod.Uc, spec: dict[str, Any]) -> dict[str, Any]:
    seed_case(vm, spec)
    events: list[dict[str, Any]] = []
    hook_checks = {"calls": 0, "register_mismatches": 0}
    mutation_state = {"done": False}

    def observe(cpu: ucmod.Uc, pc: int, size: int, which_fn: str) -> None:
        before_regs = general_register_snapshot(cpu)
        seq = len(events) + 1
        stage_before = read_word(cpu, CURR_STAGE)
        lr = cpu.reg_read(arm.UC_ARM_REG_LR)
        event = {
            "seq": seq,
            "which_fn": which_fn,
            "r0_target": hx(cpu.reg_read(arm.UC_ARM_REG_R0)),
            "r1_pname": hx(cpu.reg_read(arm.UC_ARM_REG_R1)),
            "r1_pname_label": PNAME_LABELS.get(cpu.reg_read(arm.UC_ARM_REG_R1), "UNKNOWN"),
            "r2_float_bits": hx(cpu.reg_read(arm.UC_ARM_REG_R2)),
            "current_g_CurrActiveTexture": stage_before,
            "stage_after_callback": stage_before,
            "callback_mutation": None,
        }
        if spec["mutate_at"] == seq and not mutation_state["done"]:
            new_stage = spec["mutate_to"]
            cpu.mem_write(CURR_STAGE, struct.pack("<I", new_stage))
            mutation_state["done"] = True
            event["stage_after_callback"] = new_stage
            event["callback_mutation"] = {"from": stage_before, "to": new_stage}
        events.append(event)
        cpu.reg_write(arm.UC_ARM_REG_PC, lr)
        after_regs = general_register_snapshot(cpu)
        hook_checks["calls"] += 1
        if before_regs != after_regs:
            hook_checks["register_mismatches"] += 1

    param_hook = vm.hook_add(ucmod.UC_HOOK_CODE, observe, begin=PARAM_HOOK, end=PARAM_HOOK,
                             user_data="glTexParameterf")
    env_hook = vm.hook_add(ucmod.UC_HOOK_CODE, observe, begin=ENV_HOOK, end=ENV_HOOK,
                           user_data="glTexEnvf")
    try:
        try:
            vm.emu_start(FUNCTION, STOP, count=10000)
        except ucmod.UcError as exc:
            raise RuntimeError({"case": spec["case_id"], "uc_error": str(exc),
                                "pc": hx(vm.reg_read(arm.UC_ARM_REG_PC)),
                                "events": events}) from exc
    finally:
        vm.hook_del(param_hook)
        vm.hook_del(env_hook)
    final_pc = vm.reg_read(arm.UC_ARM_REG_PC)
    final_sp = vm.reg_read(arm.UC_ARM_REG_SP)
    require(final_pc == STOP, f"{spec['case_id']}: did not return to sentinel ({final_pc:#x})")
    require(final_sp == STACK, f"{spec['case_id']}: stack imbalance ({final_sp:#x})")
    require(hook_checks["register_mismatches"] == 0,
            f"{spec['case_id']}: GL observer clobbered guest register state")
    final_stage = read_word(vm, CURR_STAGE)
    expected_stage = spec["mutate_to"] if mutation_state["done"] else spec["stage"]
    require(final_stage == expected_stage, f"{spec['case_id']}: callback stage writeback")
    if spec["mutate_at"] is not None:
        require(mutation_state["done"], f"{spec['case_id']}: callback mutation site not reached")
    return {
        "case_id": spec["case_id"],
        "category": spec["category"],
        "input": input_vector(spec),
        "events": events,
        "return": {"pc": hx(final_pc), "sp": hx(final_sp),
                   "g_CurrActiveTexture_final": final_stage},
        "observer_integrity": hook_checks,
    }


def build_matrix_specs() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    support_vectors = list(itertools.product((0, 1), repeat=4))
    filter_vectors = list(itertools.product((0, 1, 2), repeat=3))
    for state_name, _ptr_kind, flags in STATE_CASES:
        for mag, minf, mip in filter_vectors:
            for supports in support_vectors:
                case_id = f"matrix:{state_name}:f{mag}{minf}{mip}:s{''.join(map(str, supports))}"
                specs.append(make_spec(case_id, "state_filter_support_matrix", stage=3,
                    texture_state=state_name, flags=flags, filters=(mag, minf, mip), supports=supports))
    # Directly exercise every legal active-stage index, including endpoints.
    for stage in range(8):
        specs.append(make_spec(f"stage_sweep:{stage}", "all_stage_indices", stage=stage,
            texture_state="nonnull_flags_clear", filters=(1, 2, 2), supports=(1, 1, 1, 1)))
    return specs


def build_aniso_specs() -> list[dict[str, Any]]:
    limits = (-(1 << 31), -17, -1, 0, 1, 17, (1 << 31) - 1)
    return [make_spec(f"aniso:{tex}:{glob}", "anisotropy_signed_boundaries",
        stage=3, texture_state="flags_bit2_and_bit5", filters=(1, 2, 2),
        supports=(0, 0, 1, 0), texture_max_aniso=tex, global_max_aniso=glob)
        for tex, glob in itertools.product(limits, repeat=2)]


def build_lod_bias_specs() -> list[dict[str, Any]]:
    maxima = (0x00000000, f32_bits(1.0), f32_bits(3.0))
    bias_values = {
        0x00000000: (0xBF800000, 0x3F800000, 0x00000000, 0x80000000,
                     0x7FC00000, 0xFFC00000),
        f32_bits(1.0): (0xBF800000, 0x3F800000, 0xC0000000, 0x40000000,
                        0x00000000, 0x80000000, 0x7FC00000, 0xFFC00000),
        f32_bits(3.0): (0xC0400000, 0x40400000, 0xC0800000, 0x40800000,
                        0x00000000, 0x80000000, 0x7FC00000, 0xFFC00000),
    }
    paths = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 0))
    specs = []
    for max_bits in maxima:
        for bias_bits in bias_values[max_bits]:
            for supports in paths:
                ext = supports[0]
                lod = supports[1]
                path = "env" if ext else ("parameter" if lod else "disabled")
                specs.append(make_spec(
                    f"lodbias:max{max_bits:08x}:bias{bias_bits:08x}:{path}",
                    "lod_bias_float_boundaries", stage=3,
                    texture_state="flags_bit2_and_bit5", filters=(1, 2, 0),
                    supports=supports, mip_bias_bits=bias_bits,
                    max_lod_bias_bits=max_bits))
    return specs


def callback_base_spec() -> dict[str, Any]:
    return make_spec("callback:baseline", "callback_stage_reload", stage=3,
        texture_state="flags_bit2_and_bit5", filters=(1, 1, 2), supports=(1, 1, 1, 1),
        texture_max_aniso=8, global_max_aniso=16,
        mip_bias_bits=f32_bits(0.5), max_lod_bias_bits=f32_bits(3.0),
        min_mip_bits=f32_bits(0.5), max_mip_bits=f32_bits(2.5))


def check_matrix(records: list[dict[str, Any]], checks: list[dict[str, Any]]) -> None:
    matrix = [r for r in records if r["category"] == "state_filter_support_matrix"]
    checks.append({"name": "full_state_filter_support_cartesian_product",
        "passed": len(matrix) == 5 * 27 * 16,
        "observed_cases": len(matrix), "expected_cases": 5 * 27 * 16})
    # Derive the actually selected table values and support bits from recorded inputs.
    filter_seen = set()
    support_seen = set()
    state_seen = set()
    for row in matrix:
        inp = row["input"]
        stage = inp["g_CurrActiveTexture_initial"]
        filter_seen.add((inp["g_TextureFilterMag_u32"][stage],
                         inp["g_TextureFilterMin_u32"][stage],
                         inp["g_TextureFilterMip_u32"][stage]))
        support_seen.add((inp["g_SupportLODBiasExt"], inp["g_SupportLODBias"],
                          inp["g_SupportAniso"], inp["g_SupportMinMaxLOD"]))
        state_seen.add(inp["texture_state"])
    checks.append({"name": "all_27_filter_vectors_observed",
        "passed": filter_seen == set(itertools.product((0, 1, 2), repeat=3)),
        "observed_vectors": len(filter_seen), "expected_vectors": 27})
    checks.append({"name": "all_16_support_vectors_observed",
        "passed": support_seen == set(itertools.product((0, 1), repeat=4)),
        "observed_vectors": len(support_seen), "expected_vectors": 16})
    checks.append({"name": "all_texture_pointer_and_flag_states_observed",
        "passed": state_seen == {x[0] for x in STATE_CASES},
        "observed_states": sorted(state_seen), "expected_states": sorted(x[0] for x in STATE_CASES)})

    checks.append({"name": "all_8_active_stage_indices_returned",
        "passed": {r["return"]["g_CurrActiveTexture_final"] for r in records
                    if r["category"] == "all_stage_indices"} == set(range(8),),
        "observed_stages": sorted(r["return"]["g_CurrActiveTexture_final"] for r in records
                                   if r["category"] == "all_stage_indices"),
        "expected_stages": list(range(8))})

    event_count = 0
    event_arg_failures = []
    event_fn_failures = []
    for row in records:
        for event in row["events"]:
            event_count += 1
            pname = int(event["r1_pname"], 16)
            expected_target = 0x8500 if event["which_fn"] == "glTexEnvf" else 0xDE1
            if int(event["r0_target"], 16) != expected_target or event["r1_pname_label"] == "UNKNOWN":
                event_arg_failures.append(f"{row['case_id']}:{event['seq']}")
            expected_fn = "glTexEnvf" if pname == 0x8501 and row["input"]["g_SupportLODBiasExt"] else "glTexParameterf"
            if event["which_fn"] != expected_fn or len(event["r2_float_bits"]) != 10:
                event_fn_failures.append(f"{row['case_id']}:{event['seq']}")
    checks.append({"name": "all_events_have_target_pname_and_float_bit_pattern",
        "passed": not event_arg_failures and not event_fn_failures,
        "events": event_count, "bad_arguments": event_arg_failures[:20],
        "bad_function_or_float_bits": event_fn_failures[:20]})
    sampler_order_failures = []
    sampler_pnames = (0x2800, 0x2801, 0x2802, 0x2803)
    for row in records:
        observed = [int(e["r1_pname"], 16) for e in row["events"]
                    if int(e["r1_pname"], 16) in sampler_pnames]
        if observed != list(sampler_pnames):
            sampler_order_failures.append(row["case_id"])
    checks.append({"name": "four_filter_and_wrap_parameter_calls_ordered_once",
        "passed": not sampler_order_failures,
        "cases": len(records), "failures": sampler_order_failures[:20],
        "failure_count": len(sampler_order_failures)})

    # Each support vector routes the LOD-bias pname to Envf first, else Parameterf;
    # both bias extensions disabled means no 0x8501 event.
    route_failures = []
    for row in matrix:
        inp = row["input"]
        expects = bool((inp["g_SupportLODBiasExt"] or inp["g_SupportLODBias"]) and
                       (int(inp["texture_flags_selected"], 16) & 0x20))
        got = [e for e in row["events"] if int(e["r1_pname"], 16) == 0x8501]
        if len(got) != int(expects):
            route_failures.append(row["case_id"])
        elif got and got[0]["which_fn"] != ("glTexEnvf" if inp["g_SupportLODBiasExt"] else "glTexParameterf"):
            route_failures.append(row["case_id"])
    checks.append({"name": "lod_bias_support_route_and_presence", "passed": not route_failures,
                   "failing_cases": route_failures[:20], "failure_count": len(route_failures)})

    aniso_2 = [r for r in matrix if r["input"]["g_SupportAniso"] == 1 and
               int(r["input"]["texture_flags_selected"], 16) & 0x20 and
               r["input"]["g_TextureFilterMip_u32"][r["input"]["g_CurrActiveTexture_initial"]] == 2]
    aniso_other = [r for r in matrix if r["input"]["g_SupportAniso"] == 1 and
                   int(r["input"]["texture_flags_selected"], 16) & 0x20 and
                   r["input"]["g_TextureFilterMip_u32"][r["input"]["g_CurrActiveTexture_initial"]] in (0, 1)]
    checks.append({"name": "anisotropy_mip_2_and_non_2_paths",
        "passed": bool(aniso_2 and aniso_other) and
            all(sum(int(e["r1_pname"], 16) == 0x84FE for e in r["events"]) == 1 for r in aniso_2 + aniso_other),
        "mip2_cases": len(aniso_2), "other_mip_cases": len(aniso_other)})

    minmax_rows = [r for r in matrix if r["input"]["g_SupportMinMaxLOD"] == 1 and
                   (int(r["input"]["texture_flags_selected"], 16) & 0x20)]
    minmax_failures = [r["case_id"] for r in minmax_rows if
        [int(e["r1_pname"], 16) for e in r["events"] if int(e["r1_pname"], 16) in (0x813A, 0x813B)]
        .count(0x813A) != 1 or
        [int(e["r1_pname"], 16) for e in r["events"] if int(e["r1_pname"], 16) in (0x813A, 0x813B)]
        .count(0x813B) != 1]
    minmax_off_failures = [r["case_id"] for r in matrix if
        r["input"]["g_SupportMinMaxLOD"] == 0 and
        any(int(e["r1_pname"], 16) in (0x813A, 0x813B) for e in r["events"])]
    checks.append({"name": "min_max_lod_send_gate", "passed": not (minmax_failures or minmax_off_failures),
                   "enabled_cases": len(minmax_rows), "enabled_failures": minmax_failures[:20],
                   "disabled_failures": minmax_off_failures[:20]})


def check_boundaries(records: list[dict[str, Any]], checks: list[dict[str, Any]]) -> None:
    aniso = [r for r in records if r["category"] == "anisotropy_signed_boundaries"]
    pairs = {(r["input"]["g_TextureMaxAniso_i32"][3], r["input"]["g_MaxAniso_i32"]) for r in aniso}
    limits = (-(1 << 31), -17, -1, 0, 1, 17, (1 << 31) - 1)
    checks.append({"name": "anisotropy_signed_boundary_pair_matrix",
        "passed": pairs == set(itertools.product(limits, repeat=2)) and
            all(sum(int(e["r1_pname"], 16) == 0x84FE for e in r["events"]) == 1 for r in aniso),
        "cases": len(aniso), "unique_pairs": len(pairs), "expected_pairs": len(limits) ** 2})

    lod = [r for r in records if r["category"] == "lod_bias_float_boundaries"]
    observed_inputs = {(r["input"]["g_MaxLODBias_f32_bits"],
                        r["input"]["g_TextureMipBias_f32_bits"][3],
                        r["input"]["g_SupportLODBiasExt"], r["input"]["g_SupportLODBias"])
                       for r in lod}
    expected = set()
    maxima = (0x00000000, f32_bits(1.0), f32_bits(3.0))
    values = {
        0x00000000: (0xBF800000, 0x3F800000, 0x00000000, 0x80000000, 0x7FC00000, 0xFFC00000),
        f32_bits(1.0): (0xBF800000, 0x3F800000, 0xC0000000, 0x40000000, 0x00000000,
                        0x80000000, 0x7FC00000, 0xFFC00000),
        f32_bits(3.0): (0xC0400000, 0x40400000, 0xC0800000, 0x40800000, 0x00000000,
                        0x80000000, 0x7FC00000, 0xFFC00000),
    }
    for max_bits in maxima:
        for bias in values[max_bits]:
            expected.add((hx(max_bits), hx(bias), 1, 0))
            expected.add((hx(max_bits), hx(bias), 0, 1))
            expected.add((hx(max_bits), hx(bias), 0, 0))
    # Active slot is stage 3; require every non-disabled path to expose exact result bits.
    lod_events_ok = all(
        (not (r["input"]["g_SupportLODBiasExt"] or r["input"]["g_SupportLODBias"])) or
        sum(int(e["r1_pname"], 16) == 0x8501 and len(e["r2_float_bits"]) == 10 for e in r["events"]) == 1
        for r in lod)
    checks.append({"name": "lod_bias_zero_signed_zero_nan_and_out_of_range_vectors",
        "passed": observed_inputs == expected and lod_events_ok,
        "cases": len(lod), "observed_vectors": len(observed_inputs),
        "expected_vectors": len(expected), "all_outputs_bit_recorded": lod_events_ok})


def check_callbacks(records: list[dict[str, Any]], base: dict[str, Any], checks: list[dict[str, Any]],
                    policy: str, requested_at: int | None) -> None:
    callbacks = [r for r in records if r["category"] == "callback_stage_reload"]
    mutated = [r for r in callbacks if r["input"]["callback_policy"]["mutate_at_gl_seq_1based"] is not None]
    baseline = next((r for r in callbacks if r["case_id"] == "callback:baseline"), None)
    check_base = baseline is not None and len(base["events"]) > 0
    checks.append({"name": "callback_baseline_present", "passed": check_base,
                   "baseline_events": len(base["events"])})
    by_k = {r["input"]["callback_policy"]["mutate_at_gl_seq_1based"]: r for r in mutated}
    if policy == "sweep":
        expected_ks = set(range(1, len(base["events"]) + 1))
    elif policy == "single":
        expected_ks = {requested_at} if requested_at is not None else set()
    else:
        expected_ks = set()
    checks.append({"name": "requested_callback_sequence_positions_mutated",
        "passed": set(by_k) == expected_ks,
        "policy": policy, "mutated_positions": sorted(by_k), "expected_positions": sorted(expected_ks)})
    stage_checks = []
    if baseline:
        for k, row in sorted(by_k.items()):
            for i, event in enumerate(row["events"]):
                expected_stage = row["input"]["g_CurrActiveTexture_initial"] if i < k else row["input"]["callback_policy"]["mutate_to_stage"]
                stage_checks.append(event["current_g_CurrActiveTexture"] == expected_stage)
                stage_checks.append(event["stage_after_callback"] ==
                    (row["input"]["callback_policy"]["mutate_to_stage"] if i + 1 == k else expected_stage))
    checks.append({"name": "callback_stage_readback_at_every_later_hook",
        "passed": (not expected_ks) or (bool(stage_checks) and all(stage_checks)),
        "stage_observations_checked": len(stage_checks)})
    baseline_events = baseline["events"] if baseline else []
    compared = []
    if baseline:
        for k, row in sorted(by_k.items()):
            for i in range(k, min(len(baseline_events), len(row["events"]))):
                original_event = baseline_events[i]
                mutated_event = row["events"][i]
                compared.append({
                    "mutate_at": k,
                    "seq": i + 1,
                    "pname": original_event["r1_pname"],
                    "g_CurrActiveTexture": mutated_event["current_g_CurrActiveTexture"],
                    "baseline_r2_bits": original_event["r2_float_bits"],
                    "mutated_r2_bits": mutated_event["r2_float_bits"],
                    "observation": "changed_with_new_stage_table" if
                        original_event["r2_float_bits"] != mutated_event["r2_float_bits"] else
                        "unchanged_from_pre-callback_value",
                })
    at_first = [x for x in compared if x["mutate_at"] == 1]
    changed_pnames = {x["pname"] for x in at_first if x["observation"] == "changed_with_new_stage_table"}
    unchanged_pnames = {x["pname"] for x in at_first if x["observation"] == "unchanged_from_pre-callback_value"}
    classification_detected = bool(changed_pnames) and bool(unchanged_pnames)
    checks.append({"name": "callback_reread_vs_cached_register_values",
        "passed": 1 not in expected_ks or classification_detected,
        "applicable": 1 in expected_ks,
        "changed_following_stage_6": sorted(changed_pnames),
        "unchanged_after_stage_6_write": sorted(unchanged_pnames),
        "per_call_comparisons": compared})


def check_determinism(vm: ucmod.Uc, specs: list[dict[str, Any]], records: list[dict[str, Any]],
                      checks: list[dict[str, Any]]) -> None:
    chosen = specs[0]
    first = next(r for r in records if r["case_id"] == chosen["case_id"])
    again = run_case(vm, chosen)
    same = json.dumps(first, sort_keys=True, separators=(",", ":")) == json.dumps(
        again, sort_keys=True, separators=(",", ":"))
    checks.append({"name": "same_input_repeat_has_identical_trace", "passed": same,
                   "case_id": chosen["case_id"], "first_trace_sha256": sha256(json.dumps(
                       first["events"], sort_keys=True, separators=(",", ":")).encode()),
                   "repeat_trace_sha256": sha256(json.dumps(
                       again["events"], sort_keys=True, separators=(",", ":")).encode())})


def make_out_path(value: str | None) -> Path:
    scratch = Path(os.environ.get("TMPDIR", "/data/data/com.termux/files/home/.hermes/cache/scratch")).resolve()
    out = (Path(value).expanduser() if value else scratch / "wl72_cs_b_current_settings_trace.json").resolve()
    try:
        out.relative_to(scratch)
    except ValueError as exc:
        raise ValueError(f"--out must be under TMPDIR ({scratch})") from exc
    require(out.name.startswith("wl72_cs_b_"), "--out basename must start with wl72_cs_b_")
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", help="full JSON trace path under $TMPDIR/wl72_cs_b_*")
    parser.add_argument("--callback-policy", choices=("sweep", "single", "none"), default="sweep",
                        help="stage-mutation probes: every GL call, one requested call, or none")
    parser.add_argument("--mutate-at", type=int, help="1-based GL-call index for single policy")
    parser.add_argument("--mutate-to", type=int, default=6, help="new active stage (0..7), default 6")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out_path = make_out_path(args.out)
    require(0 <= args.mutate_to < 8, "--mutate-to must be in 0..7")
    if args.callback_policy == "single" and (args.mutate_at is None or args.mutate_at < 1):
        raise ValueError("--callback-policy single requires --mutate-at >= 1")
    if args.callback_policy != "single" and args.mutate_at is not None:
        raise ValueError("--mutate-at is only valid with --callback-policy single")

    raw = ORACLE.read_bytes()
    elf = pin_elf(raw)
    vm, mapping = load_image(raw, elf)
    records: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    fatal_error = None
    specs: list[dict[str, Any]] = []
    callback_base = callback_base_spec()
    try:
        specs.extend(build_matrix_specs())
        specs.extend(build_aniso_specs())
        specs.extend(build_lod_bias_specs())
        specs.append(callback_base)
        for spec in specs:
            records.append(run_case(vm, spec))

        baseline = next(r for r in records if r["case_id"] == callback_base["case_id"])
        n_calls = len(baseline["events"])
        if args.callback_policy == "sweep":
            mutation_positions = range(1, n_calls + 1)
        elif args.callback_policy == "single":
            single_at = int(args.mutate_at or 0)
            require(single_at <= n_calls,
                    f"--mutate-at {single_at} exceeds baseline GL calls ({n_calls})")
            mutation_positions = (single_at,)
        else:
            mutation_positions = ()
        for k in mutation_positions:
            spec = make_spec(f"callback:mutate_at_{k}_to_{args.mutate_to}",
                "callback_stage_reload", stage=3, texture_state="flags_bit2_and_bit5",
                filters=(1, 1, 2), supports=(1, 1, 1, 1), texture_max_aniso=8,
                global_max_aniso=16, mip_bias_bits=f32_bits(0.5),
                max_lod_bias_bits=f32_bits(3.0), min_mip_bits=f32_bits(0.5),
                max_mip_bits=f32_bits(2.5), mutate_at=k, mutate_to=args.mutate_to)
            records.append(run_case(vm, spec))

        check_matrix(records, checks)
        check_boundaries(records, checks)
        check_callbacks(records, baseline, checks, args.callback_policy, args.mutate_at)
        check_determinism(vm, specs, records, checks)
        checks.append({"name": "every_observer_preserved_gprs_and_vfp", "passed": all(
            row["observer_integrity"]["register_mismatches"] == 0 for row in records),
            "hook_calls": sum(row["observer_integrity"]["calls"] for row in records)})
        checks.append({"name": "all_target_runs_returned_to_stop_and_balanced_stack", "passed": all(
            row["return"]["pc"] == hx(STOP) and row["return"]["sp"] == hx(STACK) for row in records),
            "completed_cases": len(records)})
    except Exception as exc:
        fatal_error = f"{type(exc).__name__}: {exc}"
        checks.append({"name": "execution_completed", "passed": False, "error": fatal_error})

    failed = [check for check in checks if not check.get("passed", False)]
    report = {
        "schema": "current-settings-oracle/v1",
        "evidence": "pinned ARMv7 original bytes executed directly under Unicorn; no C translation read/imported",
        "elf": str(ORACLE),
        "elf_sha256": sha256(raw),
        "script": {"path": str(Path(__file__).resolve()),
                   "sha256": sha256(Path(__file__).read_bytes())},
        "symbol": {"name": "_Z26_SetCurrentTextureSettingsv", "va": hx(FUNCTION),
                   "size": FUNCTION_SIZE, "binding": "STB_WEAK"},
        "runtime": {"python": platform.python_version(), "unicorn": ucmod.__version__,
                    "elftools": __import__("elftools").__version__, "architecture": "ARMv7 ARM state",
                    "mapping": mapping},
        "callback_policy": {"mode": args.callback_policy, "single_at": args.mutate_at,
                             "mutate_to": args.mutate_to},
        "case_count": len(records),
        "self_checks": checks,
        "self_checks_passed": len(checks) - len(failed),
        "self_checks_failed": len(failed),
        "fatal_error": fatal_error,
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
        "events": sum(len(row.get("events", [])) for row in records),
        "fatal_error": fatal_error,
    }
    print(json.dumps(summary, sort_keys=True))
    return 1 if failed or fatal_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
