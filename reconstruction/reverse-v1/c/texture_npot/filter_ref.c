/* Independent PNG filter reference for noninterlaced RGBA8, not libpng source. */
#include <stdint.h>
#include "page_dims.h"
extern const uint8_t filtered[];
uint8_t output[BYTES];
static int magnitude(int n) { return n<0 ? -n : n; }
static int paeth(int a,int b,int c) {
    int da=magnitude(b-c), db=magnitude(a-c), dc=magnitude(a+b-2*c);
    if (da<=db && da<=dc) return a;
    return db<=dc ? b : c;
}
int drive(void) {
    const uint8_t *in=filtered;
    uint8_t *row=output;
    for (unsigned i=0;i<sizeof(dims)/sizeof(*dims);i++) {
        int pitch=dims[i][0]*4;
        for(int y=0;y<dims[i][1];y++) {
            int kind=*in++;
            for(int j=0;j<pitch;j++) {
                int a=j>=4 ? row[j-4] : 0;
                int b=y ? row[j-pitch] : 0;
                int c=y && j>=4 ? row[j-pitch-4] : 0;
                int prediction;
                switch(kind) {
                case 0: prediction=0; break;
                case 1: prediction=a; break;
                case 2: prediction=b; break;
                case 3: prediction=(a+b)>>1; break;
                case 4: prediction=paeth(a,b,c); break;
                default: return 0;
                }
                row[j]=(uint8_t)(*in++ + prediction);
            }
            row+=pitch;
        }
    }
    return BYTES;
}
