#include "rsm_reset.h"

_Static_assert(sizeof(RenderStateManager) == 952, "RenderStateManager prefix size");

extern uint8_t set_perspective;
extern uint8_t set_zbuffer;
extern uint8_t set_texlinear[8];
extern uint8_t set_texrepeat[8];
extern uint8_t set_fog;
extern uint32_t set_fog_color;
extern uint32_t set_fog_near;
extern uint32_t set_fog_far;

#define RSM_STACK_INDEX_OFFSET 0x3db8u

/* 0x167c34: RenderStateManager::Reset() */
void rsm_reset(RenderStateManager *self)
{
    set_perspective = 1u;
    set_zbuffer = 1u;
    for (uint32_t i = 0u; i < 8u; ++i) {
        set_texlinear[i] = 1u;
        set_texrepeat[i] = 0u;
    }
    set_fog = 0u;
    set_fog_color = 0u;
    set_fog_near = 0x00000000u; /* 0.0f */
    set_fog_far = 0x3f800000u;  /* 1.0f */

    self->render_state_dirty = UINT64_MAX;
    self->sampler_dirty = UINT64_MAX;

    uint32_t *const rs = self->reserved_10;
    /* Note: original does NOT write rs[0] (+0x10); it preserves whatever
     * value was there and copies it into render_state_current[0] (+0x1e0). */
    rs[1]  = 0u;          /* +0x14 */
    rs[2]  = 3u;          /* +0x18 */
    rs[3]  = 2u;          /* +0x1c */
    rs[4]  = 1u;          /* +0x20 */
    rs[5]  = 0u;          /* +0x24 */
    rs[6]  = 5u;          /* +0x28 */
    rs[7]  = 6u;          /* +0x2c */
    rs[8]  = 0u;          /* +0x30 */
    rs[9]  = 4u;          /* +0x34 */
    rs[10] = 0u;          /* +0x38 */
    rs[11] = 5u;          /* +0x3c */
    rs[12] = 1u;          /* +0x40 */
    rs[13] = 0u;          /* +0x44 */
    rs[14] = 0u;          /* +0x48 */
    rs[15] = 0u;          /* +0x4c */
    rs[16] = 1u;          /* +0x50 */
    rs[17] = 0u;          /* +0x54 */
    rs[18] = 0x3f800000u; /* +0x58 (1.0f) */
    rs[19] = 0u;          /* +0x5c */
    rs[20] = 0u;          /* +0x60 */
    rs[21] = 0u;          /* +0x64 */
    rs[22] = 0u;          /* +0x68 */
    rs[23] = 3u;          /* +0x6c */
    rs[24] = 0xfu;        /* +0x70 */
    rs[25] = 0u;          /* +0x74 */
    rs[26] = 1u;          /* +0x78 */
    rs[27] = 1u;          /* +0x7c */
    rs[28] = 1u;          /* +0x80 */
    rs[29] = 8u;          /* +0x84 */
    rs[30] = 0u;          /* +0x88 */
    rs[31] = UINT32_MAX;  /* +0x8c */
    rs[32] = UINT32_MAX;  /* +0x90 */
    rs[33] = 0u;          /* +0x94 */
    rs[34] = 5u;          /* +0x98 */
    rs[35] = 6u;          /* +0x9c */

    /* Mirror committed[0..35] -> current[0..35] (+0x1e0). */
    for (uint32_t i = 0u; i < 36u; ++i)
        self->render_state_current[i] = rs[i];

    /* Stage defaults: 8 stages x 10 uint32_t slots starting at +0xa0. */
    for (uint32_t stage = 0u; stage < 8u; ++stage) {
        uint32_t *const s = &self->sampler_committed[stage * 10u];
        s[0] = 1u;          /* +0x00 (0xa0) */
        s[1] = 1u;          /* +0x04 (0xa4) */
        s[2] = 0u;          /* +0x08 (0xa8) */
        s[3] = 0u;          /* +0x0c (0xac) */
        s[4] = 1u;          /* +0x10 (0xb0) */
        s[5] = 0u;          /* +0x14 (0xb4) */
        s[6] = 0x41800000u; /* +0x18 (0xb8, 16.0f) */
        s[7] = 0u;          /* +0x1c (0xbc) */
        s[8] = 16u;         /* +0x20 (0xc0) */
        s[9] = 2u;          /* +0x24 (0xc4) */
    }

    for (uint32_t i = 0u; i < 80u; ++i)
        self->sampler_current[i] = self->sampler_committed[i];

    *(uint32_t *)(void *)((unsigned char *)self + RSM_STACK_INDEX_OFFSET) = 0u;
    self->total_dirty = UINT64_MAX;
}

/* 0x167e50: RenderStateManager::RenderStateManager() (C1/C2) */
RenderStateManager *rsm_ctor(RenderStateManager *self)
{
    rsm_reset(self);
    return self;
}
