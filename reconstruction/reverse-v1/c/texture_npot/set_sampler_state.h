#ifndef CALly_SET_SAMPLER_STATE_H
#define CALly_SET_SAMPLER_STATE_H
#include <stdint.h>

/* ARMv7 Graphics::SetSamplerState(int, eSamplerState, unsigned int) @ 0x1804b0..0x1805b4 (260B).
 * Pinned ELF: ~/cally-oracle/libyoyo.so sha256 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a
 * Static bindings verified by set_sampler_state_bindings.py. */
extern uint32_t g_TextureFilterMag[8];   /* state 0, 0x3f286c */
extern uint32_t g_TextureFilterMin[8];   /* state 1, 0x3f284c */
extern uint32_t g_TextureWrapModeU[8];   /* state 2, 0x3f280c */
extern uint32_t g_TextureWrapModeV[8];   /* state 3, 0x3f27ec */
extern uint32_t g_TextureFilterMip[8];   /* state 4, 0x3f282c */
extern float    g_TextureMinMip[8];      /* state 5, 0x4a23d0 (written as raw u32 bits) */
extern float    g_TextureMaxMip[8];      /* state 6, 0x3f27cc (written as raw u32 bits) */
extern float    g_TextureMipBias[8];     /* state 7, 0x4a23b0 (written as raw u32 bits) */
extern uint32_t g_TextureMaxAniso[8];    /* state 8, 0x3f27ac */

void set_sampler_state(int stage, uint32_t state, uint32_t value);
#endif
