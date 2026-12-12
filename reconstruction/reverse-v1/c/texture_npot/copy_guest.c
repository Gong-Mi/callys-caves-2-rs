#include "copy_surface.h"
#include "copy_cases.h"
extern const uint32_t source_words[];
uint32_t output[OUT_WORDS];
static SurfacePrefix t;
static const uint32_t *src;
static int w,h;
static unsigned rows,clears,created,logged,errors;
static void log_call(void *, const char *);
typedef void (*Log)(void *, const char *);
static Log vtable[] = {0,0,0,log_call};
static Log *console = vtable;
void *dbg_csol __attribute__((section(".console"))) = &console;

void *clear_bytes(void *dst,int v,unsigned n) {
    if (rows || clears || created || logged || dst!=t.pixels || v || n!=4u*t.width*t.height)
        errors |= 1;
    ++clears;
    for (unsigned i=0; i<(n >> 2); i++) ((uint32_t *)dst)[i]=0;
    return dst;
}
void *copy_bytes(void *dst,const void *p,unsigned n) {
    if (created || logged || rows>=(unsigned)h || dst!=t.pixels+rows*t.width ||
        p!=src+rows*w || n!=4u*w) errors |= 2;
    ++rows;
    for (unsigned i=0; i<(n >> 2); i++) ((uint32_t *)dst)[i]=((const uint32_t *)p)[i];
    return dst;
}
void create_if_invalid(SurfacePrefix *texture,int force,int mip) {
    if (texture!=&t || force!=1 || mip!=-1 || rows!=(unsigned)h || created || logged) errors |= 4;
    ++created;
}
static void log_call(void *self,const char *text) {
    static const char expect[]="finished(2)!!\n";
    if (self!=&console || created!=1 || logged) errors |= 8;
    for (unsigned i=0;i<sizeof(expect);++i) if (text[i]!=expect[i]) errors |= 16;
    ++logged;
}
void finish_log(void) { log_call(&console,"finished(2)!!\n"); }
int drive(void) {
    unsigned pos=0;
    for(unsigned k=0;k<sizeof(cases)/sizeof(*cases);++k) {
        const unsigned *v=cases[k];
        w=v[0]; h=v[1]; t.width=v[2]; t.height=v[3]; src=source_words+v[4];
        unsigned n=v[2]*v[3];
        uint32_t *r=output+pos;
        t.pixels=r+8;
        for(unsigned i=7;i<n+9;++i) ((volatile uint32_t *)r)[i]=0x13141516;
        rows=clears=created=logged=errors=0;
        r[0]=copy_surface(&t,0,w,h,src);
        r[1]=rows; r[2]=clears; r[3]=created; r[4]=logged; r[5]=errors; r[6]=k;
        pos+=n+9;
    }
    return pos*4;
}
