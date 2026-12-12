/* ScaleTexture, ARMv7 0x181388: C semantic intermediate for positive dimensions.
 * Input axes <32768. Preserve 16.16 truncation BEFORE accumulation.
 * The external debug console is represented by a harness observer. */
#include <stdint.h>
extern void observe_scale(int,int,uint32_t *,int,int,uint32_t *);
void scale(int dw, int dh, uint32_t *dst, int sw, int sh, uint32_t *src) {
    observe_scale(dw, dh, dst, sw, sh, src);
    const int dy = (sh << 16) / dh;
    const int dx = (sw << 16) / dw;
    int fy = 0;
    for (int y = 0; y < dh; ++y, fy += dy) {
        const uint32_t *row = src + (fy >> 16) * sw;
        int fx = 0;
        for (int x = 0; x < dw; ++x, fx += dx)
            *dst++ = row[fx >> 16];
    }
}
