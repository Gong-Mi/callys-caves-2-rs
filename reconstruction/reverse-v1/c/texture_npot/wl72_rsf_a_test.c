#include "render_state_flush.h"

#include <stdint.h>

volatile uint32_t wl72_rsf_a_render_calls;
volatile uint32_t wl72_rsf_a_render_overflow;
volatile uint32_t wl72_rsf_a_render_log_state[36];
volatile uint32_t wl72_rsf_a_render_log_value[36];
volatile uint32_t wl72_rsf_a_sampler_calls;
volatile uint32_t wl72_rsf_a_sampler_overflow;
volatile uint32_t wl72_rsf_a_sampler_log_stage[80];
volatile uint32_t wl72_rsf_a_sampler_log_state[80];
volatile uint32_t wl72_rsf_a_sampler_log_value[80];
volatile uint32_t wl72_rsf_a_set_wrapper_calls;
volatile uint32_t wl72_rsf_a_flush_wrapper_calls;
RenderStateManager * volatile wl72_rsf_a_mutate_manager;
volatile uint32_t wl72_rsf_a_mutate_render_index;
volatile uint32_t wl72_rsf_a_mutate_render_value;
volatile uint32_t wl72_rsf_a_mutate_sampler_slot;
volatile uint32_t wl72_rsf_a_mutate_sampler_value;

__attribute__((noinline))
void graphics_set_render_state(uint32_t state, uint32_t value)
{
    uint32_t call_index = wl72_rsf_a_render_calls;
    if (state >= 36U || call_index >= 36U) {
        wl72_rsf_a_render_overflow = 1U;
        return;
    }
    wl72_rsf_a_render_log_state[call_index] = state;
    wl72_rsf_a_render_log_value[call_index] = value;
    wl72_rsf_a_render_calls = call_index + 1U;

    if (wl72_rsf_a_mutate_manager != 0 &&
        wl72_rsf_a_mutate_render_index == state) {
        wl72_rsf_a_mutate_manager->render_state_current[state] =
            wl72_rsf_a_mutate_render_value;
        wl72_rsf_a_mutate_render_index = UINT32_MAX;
    }
}

__attribute__((noinline))
void graphics_set_sampler_state(int stage, uint32_t state, uint32_t value)
{
    uint32_t call_index = wl72_rsf_a_sampler_calls;
    uint32_t slot;
    if (stage < 0 || stage >= 8 || state >= 10U || call_index >= 80U) {
        wl72_rsf_a_sampler_overflow = 1U;
        return;
    }
    slot = (uint32_t)stage * 10U + state;
    if (slot >= 80U) {
        wl72_rsf_a_sampler_overflow = 1U;
        return;
    }
    wl72_rsf_a_sampler_log_stage[call_index] = (uint32_t)stage;
    wl72_rsf_a_sampler_log_state[call_index] = state;
    wl72_rsf_a_sampler_log_value[call_index] = value;
    wl72_rsf_a_sampler_calls = call_index + 1U;

    if (wl72_rsf_a_mutate_manager != 0 &&
        wl72_rsf_a_mutate_sampler_slot == slot) {
        wl72_rsf_a_mutate_manager->sampler_current[slot] =
            wl72_rsf_a_mutate_sampler_value;
        wl72_rsf_a_mutate_sampler_slot = UINT32_MAX;
    }
}

__attribute__((noinline))
void wl72_rsf_a_call_set(RenderStateManager *self, int stage,
                         uint32_t state, uint32_t value)
{
    rsm_set_sampler_state(self, stage, state, value);
    wl72_rsf_a_set_wrapper_calls += 1U;
}

__attribute__((noinline))
void wl72_rsf_a_call_flush(RenderStateManager *self)
{
    rsm_flush(self);
    wl72_rsf_a_flush_wrapper_calls += 1U;
}
