# ARMv7 LoadTextureFromPNG (0x1828a4, 0x184 bytes)

Run `$PREFIX/bin/python3 -B png_load_check.py /path/to/base.apk`. Original
and ARM C at O0/O2 run in Unicorn. Every call event captures all 14 texture
words before observer effects. Check final words and raw r0 independently.
The C signature models the observed r0, not a claim about C++ spelling.

- 0x1828b4..d4: inverse bit 1 is the fifth argument. The observer returns a
  token or null and supplies test dimensions, not decoded image bytes.
- 0x1828e8..291c: invalidate first, then scale object dimensions. GL and mip
  calls consume decoded sizes. The initial scale is 1; 2 and a callback
  changing it are synthetic inputs, not observed device configuration.
- 0x182980..29dc: read flags after upload, OR 0x40, then generate for mip=1
  or mip=2 with bit 0x10. The generator observer models OR 0x20 only. Two
  cases toggle bit 0x10 during upload to distinguish a stale read.
- 0x1829a0..b8: release PNG before publishing format 6 and the generated ID.
  Null decode logs and returns zero without this release or field update.

The four page dimensions are from TXTR. Buffer, file length, GL, invalidation,
mip work and diagnostics are controlled interfaces. No actual device upload,
pixel conversion, allocation ownership or error recovery beyond this caller.
