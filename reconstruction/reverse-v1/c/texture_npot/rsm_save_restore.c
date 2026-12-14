#include "rsm_save_restore.h"

_Static_assert(sizeof(RenderStateManager) == 952, "RenderStateManager prefix size");
_Static_assert(RSM_STATE_STACK_OFFSET + RSM_STATE_STACK_DEPTH * RSM_STACK_ENTRY_STRIDE ==
                   RSM_STACK_INDEX_OFFSET,
               "state stack ends at stack_index");

extern void *memcpy(void *dst, const void *src, size_t n);
extern int ibuffer_write(void *buf, const void *data, uint32_t elem_size, uint32_t count);
extern void *dbg_csol;

typedef void (*rsm_dbg_log_fn)(void *this_ptr, const char *msg);
typedef struct {
    rsm_dbg_log_fn *vtable;
} rsm_dbg_console_t;

static void rsm_dbg_log(const char *msg)
{
    rsm_dbg_console_t *console = (rsm_dbg_console_t *)dbg_csol;
    console->vtable[3](console, msg);
}

static uint32_t rsm_load_stack_index_u32(const unsigned char *base)
{
    return *(const uint32_t *)(const void *)(base + RSM_STACK_INDEX_OFFSET);
}

static void rsm_store_stack_index_i32(unsigned char *base, int32_t value)
{
    *(int32_t *)(void *)(base + RSM_STACK_INDEX_OFFSET) = value;
}

/* 0x167fcc: RenderStateManager::SaveStates() */
void rsm_save_states(RenderStateManager *self)
{
    unsigned char *const base = (unsigned char *)self;
    uint32_t idx;

    /* Original writes state_stack[stack_index] before checking stack_index <= 31,
     * and reloads stack_index from +0x3db8 after each memcpy. When stack_index == 32,
     * the first memcpy starts at +0x3db8 and overwrites stack_index with
     * render_state_current[0]. */
    idx = rsm_load_stack_index_u32(base);
    memcpy((void *)((uintptr_t)base + RSM_STATE_STACK_OFFSET +
                    (uintptr_t)(idx * RSM_STACK_ENTRY_STRIDE)),
           base + 0x1e0u, 0x90u);

    idx = rsm_load_stack_index_u32(base);
    memcpy((void *)((uintptr_t)base + RSM_STATE_STACK_OFFSET + 0x90u +
                    (uintptr_t)(idx * RSM_STACK_ENTRY_STRIDE)),
           base + 0x270u, 0x140u);

    int32_t signed_idx = (int32_t)rsm_load_stack_index_u32(base);
    if (signed_idx <= 31) {
        rsm_store_stack_index_i32(base, signed_idx + 1);
        return;
    }

    rsm_dbg_log("GPU state stack has run out of space\n");
}

/* 0x168050: RenderStateManager::RestoreStates() */
void rsm_restore_states(RenderStateManager *self)
{
    unsigned char *const base = (unsigned char *)self;
    int32_t signed_idx = (int32_t)rsm_load_stack_index_u32(base);

    /* On underflow (stack_index <= 0), original logs via dbg_csol->vtable[3],
     * leaves stack_index unmodified, and falls through to restore from the
     * un-decremented stack_index anyway. */
    if (signed_idx <= 0) {
        rsm_dbg_log("Attempting to drop below bottom of GPU state stack\n");
    } else {
        rsm_store_stack_index_i32(base, signed_idx - 1);
    }

    for (uint32_t i = 0u; i < 36u; ++i) {
        uint32_t idx = rsm_load_stack_index_u32(base);
        uint32_t word_off = 0xeeu + idx * 0x74u + i;
        uint32_t val = *(const uint32_t *)(const void *)((uintptr_t)base +
                                                          (uintptr_t)(word_off << 2));
        rsm_set_render_state(self, i, val);
    }

    for (uint32_t stage = 0u; stage < 8u; ++stage) {
        for (uint32_t state = 0u; state < 10u; ++state) {
            uint32_t idx = rsm_load_stack_index_u32(base);
            uint32_t word_off = 0x112u + idx * 0x74u + stage * 10u + state;
            uint32_t val = *(const uint32_t *)(const void *)((uintptr_t)base +
                                                              (uintptr_t)(word_off << 2));
            rsm_set_sampler_state(self, (int)stage, state, val);
        }
    }
}

/* 0x1682cc: RenderStateManager::WriteStatesToBuffer(Buffer_Standard *) */
uint32_t rsm_write_states_to_buffer(const RenderStateManager *self, void *buffer)
{
    /* Skips render_state_current[0]: writes 35 uint32_t values starting at +0x1e4
     * and always returns 35 regardless of IBuffer::Write's return value. */
    (void)ibuffer_write(buffer, (const unsigned char *)self + 0x1e4u, 4u, 35u);
    return 35u;
}
