/* 0x189968, ARM32 semantic intermediate. Abstract observers for libpng,
 * diagnostics and the return from setjmp. No claim of native unwinding. */
#include "file_create.h"
typedef struct {Texture *owner; const uint8_t *cursor;} Cursor;
extern int sig(const uint8_t *,unsigned,unsigned);
extern void *reader(const char *,void *,void *,void *);
extern void *info_new(void *);
extern void destroy(void **,void **,void **);
extern void *jump_buf(void *,void (*)(void *,int),unsigned);
extern void jump_out(void *,int);
extern int jump_status(void *);
extern void install(void *,Cursor *,void (*)(void *,uint8_t *,unsigned));
extern void read_bytes(void *,uint8_t *,unsigned);
extern void consumed(void *,int);
extern void read_header(void *,void *);
extern void ihdr(void *,void *,uint32_t *,uint32_t *,int *,int *,void *,void *,void *);
extern void diagnostic(const char *);

void get_texture_info(Texture *t) {
    if (sig((const uint8_t *)(uintptr_t)t->encoded,0,8)) {
        diagnostic("Not a PNG");
        goto error;
    }
    void *png=reader("1.4.19",0,0,0);
    if (!png) goto error;
    void *info=info_new(png);
    if (!info) {
        destroy(&png,0,0);
        goto error;
    }
    void *end=info_new(png);
    if (!end) {
        destroy(&png,&info,0);
        goto error;
    }
    if (jump_status(jump_buf(png,jump_out,256))) {
        destroy(&png,&info,&end);
        goto error;
    }
    Cursor cursor={t,(const uint8_t *)(uintptr_t)t->encoded+8};
    install(png,&cursor,read_bytes);
    consumed(png,8);
    read_header(png,info);
    uint32_t w,h;
    int depth,color;
    ihdr(png,info,&w,&h,&depth,&color,0,0,0);
    t->format=6;
    t->width=w;
    t->height=h;
    return; /* Original success path goes directly to the epilogue. */
error:
    diagnostic("getTextureInfo :: a PNG error occured");
}
