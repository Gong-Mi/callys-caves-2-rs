# Texture recreation and release (ARMv7)

Run `$PREFIX/bin/python3 -B life_check.py /path/to/base.apk` using the same
compiler, QEMU and Python packages as cross.py. `life_vectors.h` is private
build output. The two original bodies (0x182500 and 0x1811bc) and GOT slots
are checked after linking. Calls through the GL cells are observers. The tail
branch to 0x182104 records arguments and does not upload a texture.

Inputs in receipt witnesses: g_UsingGL2, flags, slot mask (low four bits are
live handles; bit 4 selects ID base 0 vs 1), forwarded boolean, mip, kind.
Kinds: 0=null, 1=ensure, 2=standalone flush. Handle 0 is a synthetic test of
the -1 sentinel, not evidence of a live GL allocation. The g_UsingGL2=2 rows
probe equality, not device reachability. Record deletion order, the pointer and
count arguments, handle values at each callback, forwarded create arguments,
final four handles and flags. Unknown fields, return registers, driver behavior,
flag producers and actual scheduling are outside this differential.
