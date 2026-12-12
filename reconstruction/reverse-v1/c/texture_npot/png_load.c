/* ARMv7 0x1828a4, C semantic intermediate. The return is the observed
 * r0 word; no claim about the original C++ return type. */
#include "png_load.h"
uint32_t load_png(FileTexture *t,int mip) {
    int width,height;
    uint32_t id;
    void *pixels=read_png(t->encoded,t->length,&width,&height,!(t->flags & 2u));
    if (!pixels) {
        log_failure();
        return 0;
    }
    invalidate();
    const uint32_t factor=texture_scale;
    t->width=factor*(uint32_t)width;
    t->height=factor*(uint32_t)height;
    gen(1,&id);
    bind2d(0x0de1,id);
    upload(0x0de1,0,0x1908,width,height,0,0x1908,0x1401,pixels);
    /* Re-read after the call. The scaled dimensions are not upload sizes. */
    const uint32_t flags=t->flags;
    t->flags=flags|0x40u;
    if (mip==1 || (mip==2 && (flags & 0x10u)))
        generate(t,width,height,4,pixels);
    release_png();
    t->format=6;
    t->id=id;
    return id;
}
