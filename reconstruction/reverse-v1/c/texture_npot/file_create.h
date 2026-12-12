/* ARM32 semantic records, not original class definitions. */
#ifndef CALLY_FILE_CREATE_H
#define CALLY_FILE_CREATE_H
#include <stdint.h>
#include <stddef.h>
typedef struct {
    uint32_t format,width,height,field0c,flags;
    uint32_t handles[4],field24,field28,encoded,byte_size,previous;
} Texture;
typedef struct {
    uint32_t width,height,bits,field0c,gap[2],format;
} ImageInfo;
_Static_assert(sizeof(Texture)==56 && offsetof(Texture,encoded)==44,"Texture layout");
_Static_assert(sizeof(ImageInfo)==28 && offsetof(ImageInfo,format)==24,"ImageInfo layout");
extern uint32_t texture_list_head;
extern Texture *texture_alloc(uint32_t);
extern void get_texture_info(Texture *);
void set_texture_info(Texture *);
Texture *CreateTextureFromFile(const uint8_t *,uint32_t,ImageInfo *,uint32_t,uint8_t);
#endif
