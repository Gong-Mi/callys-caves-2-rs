/* ARMv7 0x182e7c. Complete, aligned file headers in the original ABI. */
#include "file_create.h"
void set_texture_info(Texture *t) {
    const uint32_t *p=(const uint32_t *)(uintptr_t)t->encoded;
    if (p[0]==0x20574152u) { /* RAW */
        t->height=p[2];
        t->width=p[1];
        t->format=p[3]==1 ? 11 : 6;
    } else if (p[0]==0x474e5089u) {
        get_texture_info(t);
    } else if (p[11]==0x21525650u) { /* PVR: height precedes width */
        t->format=6;
        t->height=p[1];
        t->width=p[2];
    }
}
