#include "rsm_ops.h"

_Static_assert(sizeof(RenderStateManager) == 952, "RenderStateManager size");

/* 0x167e64: RenderStateManager::SetRenderState(eRenderState, uint) */
void rsm_set_render_state(RenderStateManager *self, uint32_t state, uint32_t value)
{
    /* Byte-base addressing preserves the original unguarded aliasing for
     * state >= 36 into sampler_committed (+0xa0), render_state_current (+0x1e0),
     * sampler_current (+0x270), and total_dirty (+0x3b0). */
    uint32_t *const committed_slot =
        (uint32_t *)(void *)((unsigned char *)self + 0x10u + (size_t)state * 4u);
    uint32_t *const current_slot =
        (uint32_t *)(void *)((unsigned char *)self + 0x1e0u + (size_t)state * 4u);

    if (*current_slot == value)
        return;

    /* ARM register shift idiom:
     *   lo = 1u << state (0 when state >= 32)
     *   hi = (1u << (state - 32)) | (1u >> (32 - state))
     * For state < 64 this equals (uint64_t)1 << state; for state >= 64 it is 0. */
    uint64_t mask = 0;
    if (state < 64U)
        mask = UINT64_C(1) << state;

    if (*committed_slot == value)
        self->render_state_dirty &= ~mask;
    else
        self->render_state_dirty |= mask;

    *current_slot = value;
    /* 0x167eb4 ldrd r2,r3,[r0,#8] ORs sampler_dirty with updated
     * render_state_dirty and overwrites total_dirty (+0x3b0). */
    self->total_dirty = self->render_state_dirty | self->sampler_dirty;
}

/* 0x167f8c: RenderStateManager::GetRenderState(eRenderState) */
uint32_t rsm_get_render_state(const RenderStateManager *self, uint32_t state)
{
    if (state > 35U)
        return 0U;
    return self->render_state_current[state];
}

/* 0x167fa0: RenderStateManager::GetSamplerState(int, eSamplerState) */
uint32_t rsm_get_sampler_state(const RenderStateManager *self, uint32_t stage, uint32_t state)
{
    if (stage > 7U || state > 9U)
        return 0U;
    return self->sampler_current[stage * 10U + state];
}

/* 0x168294: RenderStateManager::Force() */
void rsm_force(RenderStateManager *self)
{
    self->total_dirty = UINT64_MAX;
    self->render_state_dirty = UINT64_MAX;
    /* Only stage 0 (slots 0..9, mask 0x3ff) is forced dirty, not slots 10..79. */
    self->sampler_dirty |= UINT64_C(0x3ff);
    rsm_flush(self);
}
