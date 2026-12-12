/* ARMv7 ReadPNG normal metadata path, 0x189f74..0x18a0d8 + transform blocks.
 * Entry after png_read_info. Allocation failures exit to the caller's cleanup
 * boundary, not modeled here. No libpng ABI or pixel conversion claim. */
#include <stdint.h>
#include <stddef.h>
typedef struct {
    uint32_t prefix[3],width,height,reader,info,end;
    unsigned char *pixels, **rows;
} File;
_Static_assert(sizeof(File)==40 && offsetof(File,rows)==36,"ARM32");
extern int depth(uint32_t,uint32_t);
extern int color(uint32_t,uint32_t);
extern int transparency(uint32_t,uint32_t,void *,int *,void *);
extern void gray(uint32_t);
extern void alpha(uint32_t,int,int);
extern void palette(uint32_t);
extern void header(uint32_t,uint32_t,uint32_t *,uint32_t *,int *,int *,void *,void *,void *);
extern void update(uint32_t,uint32_t);
extern uint32_t stride(uint32_t,uint32_t);
extern void *alloc_bytes(uint32_t);
extern void image(uint32_t,unsigned char **);

int png_rows(File *f) {
    int bits=depth(f->reader,f->info);
    int type=color(f->reader,f->info);
    int count=0;
    int transparent=type==3 && transparency(f->reader,f->info,0,&count,0) && count!=0;
    if (type==0 || type==4) gray(f->reader);
    if (type==0 || type==2 || (type==3 && !transparent)) alpha(f->reader,255,1);
    uint32_t w,h;
    header(f->reader,f->info,&w,&h,&bits,&type,0,0,0);
    f->width=w; f->height=h;
    if (type==3) palette(f->reader);
    update(f->reader,f->info);
    uint32_t step=stride(f->reader,f->info);
    if (!f->pixels) {
        f->pixels=alloc_bytes(step*h);
        if (!f->pixels) return 0;
    }
    f->rows=alloc_bytes(h>532676608u ? UINT32_MAX : 4*h);
    if (!f->rows) return 0;
    for (uint32_t i=0;i<h;++i) f->rows[i]=f->pixels+i*step;
    image(f->reader,f->rows);
    return 1;
}
