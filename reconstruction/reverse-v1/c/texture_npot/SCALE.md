# ScaleTexture (0x181388 in ARMv7)

Run `$PREFIX/bin/python3 -B scale_cross.py /path/to/base.apk` here. Requires the
same tools as cross.py. scale_inputs.h is generated inside a temporary directory.

For positive, non-overlapping packed 32-bit images, the first triple is the
output (width,height,pixels); the second is input. ARMv7 computes dy at
0x1813dc..e4 and dx at 0x1813fc..400. The inner loop at 0x181448..45c
uses the high half of the accumulated coordinate before advancing. For 2 -> 6,
step=21845 and output index 3 still selects source 0. Integer ratio division
per pixel would select source 1. The receipt counts disagreements with two
alternative sampling formulas, not discrepancies between original and model.

The original guest keeps the symbol body, slot, format string and the ARM
division helper or x86 thunk at original VAs, checked after linking. MIPS uses
a t9 wrapper. dbg_csol points to a synthetic observer; it checks the format,
six arguments, untouched initial destination and call count. This does not
recover the actual console. C uses a direct observer and ARM C uses Cortex-A15
integer division, not a claim of ARMv5 CPU compatibility. Both engines execute
the same original guest drive() under different startup paths. Only QEMU runs
the C candidates. Compare each output word, immediate destination guards,
source contents after return and callback status. No GL, channel decoding,
zero divisors, overlap or large signed fixed-point overflow claims.
