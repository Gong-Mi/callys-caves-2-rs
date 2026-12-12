/* ARMv7 0x18923c. Positive dimensions from ReadPNGFile, axes <32768.
 * Source and destination may be the same; all four reads precede the store. */
#include <stdint.h>
void half_rgba(int dw,int dh,void *output,int sw,int sh,void *input) {
    uint32_t *dst=output;
    const uint32_t *src=input;
    int dy=(sh<<16)/dh, dx=(sw<<16)/dw;
    int fy=0;
    for(int y=0;y<dh;y++,fy+=dy) {
        const uint32_t *row=src+(fy>>16)*sw;
        int fx=0;
        for(int x=0;x<dw;x++,fx+=dx) {
            const uint32_t *p=row+(fx>>16);
            uint32_t lanes=0;
            for(unsigned shift=0;shift<32;shift+=8) {
                unsigned sum=((p[0]>>shift)&255u)+((p[1]>>shift)&255u)
                    +((p[sw]>>shift)&255u)+((p[sw+1]>>shift)&255u);
                lanes |= (sum >> 2) << shift;
            }
            *dst++=lanes;
        }
    }
}
