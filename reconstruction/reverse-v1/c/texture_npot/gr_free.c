/* ARMv7 semantic C. A surface index is not a texture slot index. */
#include "gr_table.h"
extern volatile int tex_numb;
extern void FreeTexture(Texture *);
extern void Graphics_Flush(void);
extern void reset_target(void);
typedef struct { uint32_t opaque; int texture_index; uint32_t word8,word12; } SurfacePrefix;
extern SurfacePrefix *surface_get(int);
extern volatile int currenttargets[4],g_ApplicationSurface;
extern volatile uint32_t g_ApplicationWidth,g_ApplicationHeight;

/* 0x173e2c: preserve the original byte, including noncanonical active values. */
int gr_texture_exists(int index) {
    if (index<0 || index>=tex_numb) return 0;
    return gr_table.slots[index]->active;
}

/* 0x173f84: reload the table after the external release. */
void gr_texture_free(int index) {
    if (!gr_texture_exists(index)) return;
    GRSlot *slot=gr_table.slots[index];
    if (slot->texture) {
        FreeTexture(slot->texture);
        slot=gr_table.slots[index];
        slot->texture=0;
    }
    slot->active=0;
}

/* 0x171a90: reset once if any tracked target matches, then re-read +4. */
SurfacePrefix *free_surface_data(int index) {
    SurfacePrefix *s=surface_get(index);
    if (!s) return 0;
    for (unsigned i=0;i<4;i++) {
        if (currenttargets[i]==index) {
            reset_target();
            break;
        }
    }
    gr_texture_free(s->texture_index);
    return s;
}

/* 0x171ae4: full-width stores, not GRSlot dimensions. */
int gr_texture_free_only(int index) {
    Graphics_Flush();
    volatile SurfacePrefix *s=free_surface_data(index);
    if (!s) return 0;
    s->word8=0;
    s->texture_index=-1;
    s->word12=0;
    if (g_ApplicationSurface==index) {
        g_ApplicationWidth=1;
        g_ApplicationHeight=1;
    }
    return 1;
}
