/* Semantic C, ARMv7 0x1811bc and 0x182500. Field names are local.
 * Return registers are not part of the checked interface. */
#include "life.h"

void flush(TextureWords *t) {
    if (t->texture != UINT32_MAX) {
        del_tex(1, &t->texture);
        t->texture = UINT32_MAX;
    }
    if (t->frame != UINT32_MAX) {
        (gl2 == 1 ? del_fb : del_fb_oes)(1, &t->frame);
        t->frame = UINT32_MAX;
    }
    if (t->depth0 != UINT32_MAX) {
        (gl2 == 1 ? del_rb : del_rb_oes)(1, &t->depth0);
        t->depth0 = UINT32_MAX;
    }
    if (t->depth1 != UINT32_MAX) {
        (gl2 == 1 ? del_rb : del_rb_oes)(1, &t->depth1);
        t->depth1 = UINT32_MAX;
    }
}

void ensure(TextureWords *t, int invalidate, int mip) {
    if (!t) return;
    int change = 0;
    switch (mip) {
    case 0: change = (t->flags & 0x20) != 0; break;
    case 1: change = (t->flags & 0x60) == 0x40; break;
    case 2: change = (t->flags & 0x30) == 0x10; break;
    }
    if (change || t->texture == UINT32_MAX) {
        flush(t);
        create(t, invalidate, mip);
    }
}
