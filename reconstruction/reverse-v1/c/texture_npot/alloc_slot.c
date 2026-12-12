/* ARMv7 AllocTexture, 0x173944. Only normal representable table sizes.
 * A returned index is not marked occupied here; GR_Texture_Create does it. */
#include "gr_table.h"
extern volatile int tex_numb;
extern void resize_slots(GRSlot ***,uint32_t,const char *,int);
extern GRSlot *allocate_slot(uint32_t,const char *,int,int);

int alloc_slot(void) {
    static const char tag[]="jni/../jni/yoyo/../../../Files/Graphics/Graphics_Texture.cpp";
    const int before=tex_numb;
    if (before<0) return 0;
    for (int i=0;i<before;i++) {
        if (!gr_table.slots[i]->active) return i;
    }
    resize_slots(&gr_table.slots,((uint32_t)before+1)*4,tag,72);
    const int after=tex_numb;
    gr_table.count=after+1;
    tex_numb=after+1;
    GRSlot **slots=gr_table.slots;
    GRSlot *fresh=allocate_slot(sizeof(GRSlot),tag,77,1);
    slots[after]=fresh;
    return before;
}
