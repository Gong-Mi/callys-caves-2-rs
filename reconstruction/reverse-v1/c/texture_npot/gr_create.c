/* ARMv7 0x173cdc, GR_Texture_Create. Names describe only observed slots. */
#include "file_create.h"
typedef struct {
    Texture *texture;
    uint16_t width,height;
    float inverse_width,inverse_height;
    uint8_t active;
} GRSlot;
_Static_assert(sizeof(void *)==4 && offsetof(GRSlot,active)==16,"ARM32 slot");
extern struct GRTable {uint32_t opaque; GRSlot **slots;} gr_table;
extern int alloc_slot(void);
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
