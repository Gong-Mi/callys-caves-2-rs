# ARMv7 in-place PNG reduction

Run `$PREFIX/bin/python3 -B half_check.py /path/to/base.apk` with QEMU ARM,
Clang/LLD, Pillow, NumPy and the existing harness environment. The two headers
used by half_guest.c are generated in the private build directory. The original
leg binds ReadPNGFile, HalfTextureRGBA, __divsi3 and two GOT words at the
original addresses. Only allocation, deletion and ReadPNG use observers.
The two compiled C legs link png_read.c and half_rgba.c directly.

Only positive dimensions and the floor-halving caller are measured. For an axis
2m+1, the step is 2 + trunc(65536/m)/65536. For i < m the fractional part
cannot advance a whole pixel. Hence sample origins are 2i, with the last odd
column/row dropped. Compare against independent unsigned channel block sums,
including alpha, not an interpolating image library. Original ARM performs
four loads at 0x1892fc..0x189310 and a packed write at 0x1893a8.

Each case performs a fresh call, then two cache hits (same policy, then reversed)
with a different input token. Check one decode, pointer identity, first and
cached dimension reports, both guards and all final bytes, including the tail
outside the reduced rectangle. Receipt triples mean (fresh reported size,
internal size, reversed-policy cached report). The positive synthetic factors
are not proof of script activation. PNG bytes are converted by Pillow; this is
not the game decoder, GL driver or proof that live pages are reduced.
