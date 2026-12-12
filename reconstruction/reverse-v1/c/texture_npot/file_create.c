/* ARMv7 0x182f3c. The header dispatch may change all three output fields. */
#include "file_create.h"
Texture *CreateTextureFromFile(const uint8_t *bytes,uint32_t size,
                               ImageInfo *out,uint32_t format,uint8_t mode) {
    Texture *t=texture_alloc(sizeof(*t));
    uint32_t previous=texture_list_head;
    t->encoded=(uint32_t)(uintptr_t)bytes;
    texture_list_head=(uint32_t)(uintptr_t)t;
    t->previous=previous;
    t->flags=mode ? 0 : 2;
    t->width=t->height=t->field0c=t->field24=t->field28=0;
    for (unsigned i=0;i<4;i++) t->handles[i]=UINT32_MAX;
    t->byte_size=size;
    t->format=format;
    set_texture_info(t);
    out->format=t->format;
    out->height=t->height;
    out->width=t->width;
    out->field0c=0;
    out->bits=t->format==6 ? 32 : 16;
    return t;
}
