#ifndef CALly_RENDER_STATE_FLUSH_H
#define CALly_RENDER_STATE_FLUSH_H
#include <stdint.h>
#include <stddef.h>

/* ARMv7 RenderStateManager::SetSamplerState(int, eSamplerState, uint) @ 0x167ef4 (152B)
 * and RenderStateManager::Flush() @ 0x168134 (352B).
 * Pinned ELF: ~/cally-oracle/libyoyo.so sha256 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a
 * Layout derived from exact field displacements in both functions. */
typedef struct RenderStateManager {
    uint64_t render_state_dirty;          /* +0x000 (bits 0..35 used by Flush) */
    uint64_t sampler_dirty;               /* +0x008 (bits 0..63; slots >=64 never set/cleared) */
    uint32_t reserved_10[36];             /* +0x010 .. +0x09c */
    uint32_t sampler_committed[80];       /* +0x0a0 .. +0x1dc */
    uint32_t render_state_current[36];    /* +0x1e0 .. +0x26c */
    uint32_t sampler_current[80];         /* +0x270 .. +0x3ac */
    uint64_t total_dirty;                 /* +0x3b0 (944) */
} RenderStateManager;

_Static_assert(offsetof(RenderStateManager, sampler_committed) == 0xa0, "ARM32 layout");
_Static_assert(offsetof(RenderStateManager, render_state_current) == 0x1e0, "ARM32 layout");
_Static_assert(offsetof(RenderStateManager, sampler_current) == 0x270, "ARM32 layout");
_Static_assert(offsetof(RenderStateManager, total_dirty) == 944, "ARM32 layout");

void rsm_set_sampler_state(RenderStateManager *self, int stage, uint32_t state, uint32_t value);
void rsm_flush(RenderStateManager *self);
#endif
