# CopySurface: ARMv7 semantic C intermediate

Run `$PREFIX/bin/python3 -B copy_check.py /path/to/base.apk` with Pillow and the
existing texture harness dependencies. `copy_cases.h` and raw input are generated
in a private temp directory. No decoded game assets are stored in Git.

The guest runs the original body at 0x183000 (including both pool words), or
C at O0/O2. At 0x183048..54 either larger destination axis selects a full
clear before the row loop. Rows advance by destination width on output and
source width on input. At 0x183094 the next call has arguments (texture,1,-1);
logging follows. For a zero axis the original returns 1 without these effects.
Only non-overlapping, representable, nonnegative dimensions where both destination
axes are at least the corresponding source axes are in scope. The texture object
is synthetic. Row copy, clear, create-if-invalid and console use shared observers.
Check call arguments/order, return, number of rows and clears, immediate guards
and every destination byte against a separately constructed reference.

Use four full TXTR pages decoded to RGBA by Pillow and one 13x7 crop per page
placed in 16x8, plus synthetic dimension cases. This measures the copy routine
with resource-derived data, not the actual Android decoder, route or GPU upload.
Compiled mutations change stride, clear predicate or creation argument separately.
