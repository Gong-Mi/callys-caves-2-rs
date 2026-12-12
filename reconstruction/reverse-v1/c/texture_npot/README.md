# Texture NPOT: isolated differential, C semantic intermediate

Run `$PREFIX/bin/python3 -B check.py /path/to/base.apk` with pyelftools,
Unicorn and clang/LLD. The APK hash is pinned. No APK installation or ELF
initializers. The two functions in each original run in Unicorn against
synthetic 32-bit values and a guarded texture prefix, as does ARM C at O0/O2.
All legs must agree with the same independent bit-count and field-trace checks.
`receipt.json` records successful runs, addresses, hashes and rejected mutants.

x86 caller tests AL, not EAX (512 gives 0x101 in EAX). MIPS o32 little endian:
original GOT word at 0x610250 resolves to 0x1ce828. MIPS read observations are
three executed lw sites with computed addresses, not exhaustive read hooks;
writes use memory hooks. Other legs track reads/writes in the 64-byte window.
The flags bit is sticky. This tests neither real texture allocation nor rendering.
No claim about the complete class, signed dimension validity, or C++ spelling.

## Linux-user cross-run

Run `$PREFIX/bin/python3 -B cross.py /path/to/base.apk` with qemu-arm,
qemu-i386 and qemu-mipsel. Builds temporary static guests, verifies original
symbol bytes at the original VAs (including x86 PC thunk or MIPS GOT slot),
then compares QEMU raw original output with fresh Unicorn records. The MIPS
entry wrapper supplies t9; the original nested jalr and delay slot are intact.
C is compiled separately at O0 and O2 for each ABI. For C versus original only,
compare the low byte of x86 bool returns; all other bytes including the 64-byte
texture window must agree. QEMU verifies final memory, not access ordering.
`vectors.h` is generated in the temp directory. No original code is committed.

## Size and shared limit

Run `$PREFIX/bin/python3 -B size_cross.py /path/to/base.apk` in this directory.
The harness generates `size_inputs.h` privately. For each ABI it reads the ELF
initial MAX_TEXTURE_SIZE, then changes that word before every case and checks
(getter, rounded size, final limit). Includes a repeated 2048 sweep after 4096.
Unicorn originals, Linux-user originals and C O0/O2 must all match the same
bit-length formula. Negative controls run on ARMv7 O2. The C file is a semantic
intermediate, not a recovered C++ class. No GL initialization or assumption
about device limits. The excluded high-input/high-cap pairs can reach signed
wrap and are not execution-tested. No inferred call edge to the NPOT marker.
