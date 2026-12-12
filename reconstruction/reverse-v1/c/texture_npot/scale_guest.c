#include <stdint.h>
#include "scale_inputs.h"
extern void scale(int,int,uint32_t *,int,int,uint32_t *);
typedef void (*Log)(void *,const char *,int,int,uint32_t *,int,int,uint32_t *);
static uint32_t input[CAP+2];
uint32_t output[WORDS];
static uint32_t *record;
static unsigned current;
static void logger(void *,const char *,int,int,uint32_t *,int,int,uint32_t *);
static Log table[] = {0,0,0,logger};
static Log *console = table;
void *dbg_csol __attribute__((section(".debugcell"))) = &console;
static const char fmt[] = "ScaleTexture( %d, %d, 0x%X, %d,%d, 0x%X\n";
static void logger(void *self,const char *s,int w,int h,uint32_t *d,int a,int b,uint32_t *p) {
    const int *v = dims[current];
    int ok = self == &console && w == v[0] && h == v[1] && d == record+2 &&
             a == v[2] && b == v[3] && p == input+1;
    for (unsigned i=0; i<sizeof(fmt); ++i) if (s[i] != fmt[i]) ok = 0;
    for (int i=0; i<w*h; ++i) if (d[i] != 0xdeadbeef) ok = 0;
    record[0] += ok ? 1 : 0x10000;
}
void observe_scale(int w,int h,uint32_t *d,int a,int b,uint32_t *p) {
    logger(&console,fmt,w,h,d,a,b,p);
}
static uint32_t pixel(unsigned i) { return (i * 0x9e3779b1u) ^ 0xa51ce709u; }
int drive(void) {
    unsigned pos=0;
    for (current=0; current<sizeof(dims)/sizeof(*dims); ++current) {
        const int *v=dims[current];
        unsigned n=v[0]*v[1], m=v[2]*v[3];
        record=output+pos;
        record[0]=0;
        for(unsigned i=0;i<n+2;i++) record[i+1]=0xdeadbeef;
        for(unsigned i=0;i<m+2;i++) input[i]=pixel(i);
        scale(v[0],v[1],record+2,v[2],v[3],input+1);
        for(unsigned i=0;i<m+2;i++) if(input[i]!=pixel(i)) record[0]=0xffffffff;
        pos+=n+3;
    }
    return pos*4;
}
