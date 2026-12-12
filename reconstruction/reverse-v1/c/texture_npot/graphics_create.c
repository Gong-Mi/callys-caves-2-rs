/* ARMv7 Graphics::CreateTexture, 0x18269c. Normal nonnegative dimensions. */
#include "graphics_create.h"
struct TexturePrefix { uint32_t unknown0,width,height,unknown12,flags; };
extern void mark(volatile struct TexturePrefix *);

Texture *Graphics_CreateTexture(int width,int height,int field0c,int flags,int format) {
    if (!width || !height) {
        Texture *t=texture_alloc(sizeof(*t));
        t->width=t->height=t->field0c=0;
        t->field24=t->field28=0;
        /* 0x18282c..0x182884 leaves +0x20 as supplied by the allocator. */
        t->handles[2]=t->handles[1]=t->handles[0]=0;
        t->encoded=t->byte_size=t->flags=0;
        uint32_t prev=texture_list_head;
        texture_list_head=(uint32_t)(uintptr_t)t;
        t->format=format;
        t->previous=prev;
        return t;
    }
    int w=size_for(width);
    int h=size_for(height);
    if (g_SupportNPOT) { w=width; h=height; }
    Texture *t=texture_alloc(sizeof(*t));
    t->field24=t->field28=t->encoded=t->byte_size=t->flags=0;
    t->width=w; t->height=h;
    uint32_t prev=texture_list_head;
    t->field0c=field0c;
    texture_list_head=(uint32_t)(uintptr_t)t;
    t->previous=prev;
    t->format=format;
    for (int i=0;i<4;i++) t->handles[i]=UINT32_MAX;
    invalidate();
    if (!(flags&2)) {
        uint32_t p=pixel_alloc(((uint32_t)w*h+4u)*4u,
            "jni/../jni/yoyo/../../../Files/Graphics_API/CommonOpenGL/TexturesM.cpp",0x506,0);
        t->field24=t->field28=p;
        return t;
    }
    t->field24=t->field28=0;
    gen(1,&t->handles[0]);
    bind2d(0x0de1,t->handles[0]);
    upload(0x0de1,0,0x1908,w,h,0,0x1908,0x1401,0);
    /* Reuse the separately recovered marker without type-punning the object. */
    struct TexturePrefix prefix={t->format,t->width,t->height,t->field0c,t->flags};
    mark(&prefix);
    if (prefix.flags!=t->flags) t->flags=prefix.flags;
    setup_fbo(t,w,h);
    return t;
}
