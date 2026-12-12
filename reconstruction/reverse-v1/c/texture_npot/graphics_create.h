#ifndef CALLY_GRAPHICS_CREATE_H
#define CALLY_GRAPHICS_CREATE_H
#include "file_create.h"
_Static_assert(offsetof(Texture,field0c)==12 && offsetof(Texture,handles)==20 &&
               offsetof(Texture,field28)==40,"ARM32 texture");
Texture *Graphics_CreateTexture(int width,int height,int field0c,int flags,int format);
extern int32_t size_for(int32_t dimension);
extern volatile uint8_t g_SupportNPOT;
extern void invalidate(void);
extern uint32_t pixel_alloc(uint32_t,const char *,int,int);
extern void (*gen)(int,uint32_t *);
extern void (*bind2d)(unsigned,uint32_t);
extern void (*upload)(int,int,int,int,int,int,int,int,void *);
extern void setup_fbo(Texture *,int,int);
#endif
