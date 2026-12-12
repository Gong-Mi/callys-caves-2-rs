/* ARMv7 ReadPNGFile 0x18a24c. 32-bit ABI semantic intermediate.
 * Scope: positive scale, positive decoder dimensions. No ownership inference
 * beyond allocation/publication and the explicit failure delete. */
#include <stdint.h>
#include <stddef.h>
typedef struct {
    uint8_t state, pad[3];
    void *data;
    int length, width, height;
    uint32_t opaque[3];
    void *pixels, *aux;
} PNGFile;
_Static_assert(sizeof(PNGFile)==40 && offsetof(PNGFile,pixels)==32,"ARM32");
extern PNGFile *volatile current_png;
extern volatile int texture_scale;
extern PNGFile *allocate_png(unsigned);
extern void delete_png(PNGFile *);
extern int decode_png(PNGFile *);
extern void half_rgba(int,int,void *,int,int,void *);

void *read_file(void *data,int length,int *width,int *height,_Bool allow_scale) {
    PNGFile *f=current_png;
    int factor=texture_scale;
    if (!allow_scale) factor=1;
    if (!f) {
        f=allocate_png(sizeof(*f));
        f->state=0;
        f->pixels=0;
        f->aux=0;
        f->data=data;
        f->length=length;
        current_png=f;
        if (!decode_png(f)) {
            delete_png(current_png);
            current_png=0;
            *width=-1;
            *height=-1;
            return 0;
        }
        f=current_png;
        for (int remaining=factor; remaining>1 && f->width>1 && f->height>1; remaining>>=1) {
            half_rgba(f->width>>1,f->height>>1,f->pixels,f->width,f->height,f->pixels);
            f=current_png;
            f->width/=2;
            f->height/=2;
        }
    }
    *width=f->width/factor;
    *height=f->height/factor;
    return f->pixels;
}
