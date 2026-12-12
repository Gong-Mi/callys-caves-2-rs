/* ARMv7 0x183000. C semantic intermediate, not the original class declaration.
 * Domain: valid, disjoint packed RGBA words, 0 <= source axes <= destination
 * axes, representable strides and byte counts. Zero dimensions are no-ops. */
#include "copy_surface.h"
int copy_surface(SurfacePrefix *t, int unused, int w, int h, const uint32_t *src) {
    (void)unused;
    if (!t->height || !t->width || !h || !w) return 1;
    uint32_t *dst = t->pixels;
    if (t->width > w || t->height > h)
        clear_bytes(dst, 0, 4u * t->width * t->height);
    for (int y = 0; y < h; ++y)
        copy_bytes(dst + y*t->width, src + y*w, 4u*w);
    create_if_invalid(t, 1, -1);
    finish_log();
    return 1;
}
