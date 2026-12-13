#include "render_state_flush.h"

_Static_assert(sizeof(RenderStateManager) == 952, "RenderStateManager size");

extern void graphics_set_render_state(uint32_t state, uint32_t value);
extern void graphics_set_sampler_state(int stage, uint32_t state, uint32_t value);

void rsm_set_sampler_state(RenderStateManager *self, int stage, uint32_t state, uint32_t value)
{
    const uint32_t slot = (uint32_t)stage * 10U + state;
    /* Byte-base field addressing preserves original aliasing for slots >= 80:
     * committed[slot] aliases render_state_current[slot-80] at +0x1e0, and
     * current[80] aliases total_dirty low word at +0x3b0 (observed in original). */
    uint32_t *const committed_slot =
        (uint32_t *)(void *)((unsigned char *)self + 0xa0u + (size_t)slot * 4u);
    uint32_t *const current_slot =
        (uint32_t *)(void *)((unsigned char *)self + 0x270u + (size_t)slot * 4u);
    const uint32_t current = *current_slot;

    if (current == value)
        return;

    /* ARM register shifts yield zero for these synthesized bits at slot >= 64. */
    uint64_t mask = 0;
    if (slot < 64U)
        mask = UINT64_C(1) << slot;

    if (*committed_slot == value)
        self->sampler_dirty &= ~mask;
    else
        self->sampler_dirty |= mask;

    *current_slot = value;
    /* 0x167f4c ldrd r2, r3, [r0] reads render_state_dirty (+0), ORs updated
     * sampler_dirty, and 0x167f58 strd overwrites total_dirty (+944). */
    self->total_dirty = self->render_state_dirty | self->sampler_dirty;
}

void rsm_flush(RenderStateManager *self)
{
    if (*(const volatile uint64_t *)&self->render_state_dirty != 0) {
        for (uint32_t index = 0; index < 36U; ++index) {
            const uint64_t dirty = *(const volatile uint64_t *)&self->render_state_dirty;
            if (((dirty >> index) & UINT64_C(1)) != 0) {
                const uint32_t value = self->render_state_current[index];
                graphics_set_render_state(index, value);

                /* The original reloads current[index] after the graphics call. */
                const uint32_t writeback =
                    *(const volatile uint32_t *)&self->render_state_current[index];
                self->reserved_10[index] = writeback;
            }
        }
        self->render_state_dirty = 0;
    }

    if (*(const volatile uint64_t *)&self->sampler_dirty != 0) {
        for (uint32_t slot = 0; slot < 80U; ++slot) {
            const uint64_t dirty = *(const volatile uint64_t *)&self->sampler_dirty;
            uint32_t hit = 0;
            if (slot < 64U)
                hit = (uint32_t)((dirty >> slot) & UINT64_C(1));

            if (hit != 0) {
                /* The source load precedes the slot-pointer increment in the original. */
                const uint32_t value = self->sampler_current[slot];
                /* Original signed-magic division is exact for nonnegative slots 0..79. */
                const uint32_t stage =
                    (uint32_t)(((uint64_t)slot * UINT64_C(0x66666667)) >> 34);
                const uint32_t state = slot - stage * 10U;
                graphics_set_sampler_state((int)stage, state, value);

                /* The original reloads current[slot] after the graphics call. */
                const uint32_t committed =
                    *(const volatile uint32_t *)&self->sampler_current[slot];
                self->sampler_committed[slot] = committed;
            }
        }
        self->sampler_dirty = 0;
    }

    self->total_dirty = 0;
}
