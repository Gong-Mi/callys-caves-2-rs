/* Use the same 40-byte model layout via the existing single-unit declaration. */
#include <stdint.h>
#include "half_vectors.h"
extern uint32_t output[];
extern void *read_file(void *,int,int *,int *,_Bool);
extern void half_rgba(int,int,void *,int,int,void *);
#include "model_layout.h"
static PNGFile file;
static unsigned calls, issue;
static uint32_t *pixels;
static int w,h;
PNGFile *volatile current_png __attribute__((section(".cached_png")));
volatile int texture_scale __attribute__((section(".scale_word")));
PNGFile *allocate_png(unsigned bytes) {
    if(bytes!=40 || current_png) issue|=1;
    return &file;
}
void delete_png(PNGFile *p) { (void)p; issue|=2; }
int decode_png(PNGFile *p) {
    if(p!=&file || p!=current_png || file.pixels || file.aux) issue|=4;
    file.width=w; file.height=h; file.pixels=pixels;
    ++calls;
    return 1;
}
int drive(void) {
    for(unsigned i=0;i<sizeof(vectors)/sizeof(*vectors);i++) {
        const int *v=vectors[i];
        uint32_t *record=output+v[0];
        w=v[1]; h=v[2]; texture_scale=v[3]; current_png=0;
        calls=issue=0;
        pixels=record+10;
        int x=-1,y=-1;
        void *p=read_file(pixels,w*h*4,&x,&y,v[4]);
        record[0]=x; record[1]=y;
        record[2]=file.width; record[3]=file.height;
        if(p!=pixels) issue|=8;
        /* A second read with unchanged policy must preserve the first report. */
        p=read_file(record,1,&x,&y,v[4]);
        if(p!=pixels || (unsigned)x!=record[0] || (unsigned)y!=record[1] ||
           (unsigned)file.width!=record[2] || (unsigned)file.height!=record[3]) issue|=32;
        /* Different input token and inverted policy, but identical cache. */
        p=read_file(record,1,&x,&y,!v[4]);
        if(p!=pixels || current_png!=&file) issue|=16;
        record[4]=x; record[5]=y; record[6]=calls; record[7]=issue;
        record[8]=i;
    }
    return OUTPUT_BYTES;
}
