#ifndef CALLY_GR_TABLE_H
#define CALLY_GR_TABLE_H
#include "file_create.h"
typedef struct {
    Texture *texture;
    uint16_t width,height;
    float inverse_width,inverse_height;
    uint8_t active;
} GRSlot;
_Static_assert(sizeof(GRSlot)==20 && offsetof(GRSlot,active)==16,"ARM32 slot");
extern struct GRTable {int count; GRSlot **slots;} gr_table;
_Static_assert(offsetof(struct GRTable,slots)==4,"ARM32 table");
extern int alloc_slot(void);
#endif
