# ARMv7 pinned TXTR pixel differential

Run `$PREFIX/bin/python3 -B decode_check.py /path/to/base.apk` with pyelftools,
Unicorn, Pillow, Clang/LLD and qemu-arm. page_dims.h and the scanline payload
are temporary build inputs. Receipt contains hashes, not game pixel data.

Each page uses two fresh machines. The first enters ReadPNGFile and explicitly
calls FreePNGFile after copying pixels. The second enters LoadTextureFromPNG
with mip=0, a synthetic file texture and the original page flag. Capture the
bytes and ABI at glTexImage2D; check format, dimensions, flags, handle and
cleaned-up cache. Neither leg uses Pillow to supply pixels. ReadPNG and the
bundled ARM/Thumb libpng run, including their own PNG read callback, image and
row loops. The imported zlib stream, libc memory routines and allocations are
modeled. setjmp returns normally; no error-unwind claim. Texture invalidation
and GL are observers. This is not a measurement of a device driver or the game
loader. Restrict this offline probe to the fixed input and generated control.

Compare the streams byte-for-byte with Pillow and independent C unfiltering
of host-inflated IDAT (RGBA8 noninterlaced only). The C reference is not a
source recovery of libpng or zlib. All four real pages only use filter zero.
The stride mutant is intentionally reported as undetected on these assets;
require its rejection on the generated 13x10 five-filter control instead.
The forced-opaque mutant must fail on every real page and on the control.
