/* ARMv7 0x173cdc, GR_Texture_Create. Names describe only observed slots. */
#include "gr_table.h"
int gr_create(const uint8_t *bytes,uint32_t length,_Bool unused,_Bool mode) {
    (void)unused;
    int index=alloc_slot();
    ImageInfo info;
    Texture *t=CreateTextureFromFile(bytes,length,&info,6,mode);
    GRSlot *s=gr_table.slots[index];
    s->height=(uint16_t)info.height;
    s->active=1;
    s->width=(uint16_t)info.width;
    s->texture=t;
    s->inverse_width=1.0f/(float)info.width;
    s->inverse_height=1.0f/(float)info.height;
    return index;
}
