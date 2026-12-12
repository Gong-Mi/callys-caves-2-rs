#include "life.h"
#include "life_vectors.h"
static TextureWords t;
static uint32_t *r;
static unsigned initial[4], done, count, bad;
static uint32_t *field(unsigned i) {
    return i==0 ? &t.texture : i==1 ? &t.frame : i==2 ? &t.depth0 : &t.depth1;
}
static void event(unsigned v) {
    if (count<5) r[count]=v;
    else bad |= 1;
    ++count;
    for (unsigned i=0;i<4;i++)
        if (*field(i)!=((done>>i & 1) ? UINT32_MAX : initial[i])) bad |= 2;
}
static void deletion(unsigned kind,int n,uint32_t *p) {
    unsigned i=0;
    while (i<4 && field(i)!=p) ++i;
    if (i==4 || n!=1 || (done>>i & 1)) bad |= 4;
    event(kind*16+i);
    done |= 1u<<i;
}
#define OBS(name,id) static void name(int n,uint32_t *p) {deletion(id,n,p);}
OBS(dt,1) OBS(df,2) OBS(dr,3) OBS(dfo,4) OBS(dro,5)
#ifndef ORIGINAL
Delete del_tex,del_fb,del_rb,del_fb_oes,del_rb_oes;
volatile int gl2;
#endif
void create(TextureWords *obj,int invalidate,int mip) {
    if (obj!=&t) bad |= 8;
    event(0x80);
    r[5]=invalidate; r[6]=mip;
}
uint32_t output[CASES*13];
int drive(void) {
    del_tex=dt; del_fb=df; del_rb=dr; del_fb_oes=dfo; del_rb_oes=dro;
    for(unsigned k=0;k<CASES;k++) {
        const int *v=inputs[k];
        gl2=v[0]; t.flags=v[1];
        for(unsigned i=0;i<4;i++)
            *field(i)=initial[i]=(v[2]>>i & 1) ? (i*11u + (v[2]>>4)) : UINT32_MAX;
        r=output+13*k; done=count=bad=0;
        for(unsigned j=0;j<13;j++) ((volatile uint32_t *)r)[j]=0;
        if (v[5]==2) flush(&t);
        else ensure(v[5] ? &t : 0,v[3],v[4]);
        for(unsigned j=0;j<4;j++) r[7+j]=*field(j);
        r[11]=t.flags;
        r[12]=bad;
    }
    return sizeof(output);
}
