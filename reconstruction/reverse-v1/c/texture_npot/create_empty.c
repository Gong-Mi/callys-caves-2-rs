/* ARMv7 GR_Texture_Create_Empty 0x173a24. Slot dimensions refer to
 * the request; normalized coordinates use the backing texture instead. */
#include "gr_table.h"
extern Texture *Graphics_CreateTexture(int width,int height,int unit,int flags,int format);
extern volatile uint8_t g_createsurfacedepthbuffers;

int create_empty(int width,int height,int option,int extra,int format) {
    int index=alloc_slot();
    int flags=0;
    if (option) {
        flags=extra ? 10 : 2;
        if (g_createsurfacedepthbuffers) flags|=4;
    }
    int actual_format=format==1 ? 12 : format==2 ? 13 : 6;
    Texture *texture=Graphics_CreateTexture(width,height,1,flags,actual_format);
    GRSlot *slot=gr_table.slots[index];
    slot->width=(uint16_t)width;
    slot->height=(uint16_t)height;
    slot->active=1;
    slot->texture=texture;
    if (texture) {
        slot->inverse_width=1.0f/(float)(int32_t)texture->width;
        slot->inverse_height=1.0f/(float)(int32_t)texture->height;
    } else {
        slot->inverse_width=1.0f;
        slot->inverse_height=1.0f;
    }
    return index;
}
