#ifndef CALLY_RSM_OPS_H
#define CALLY_RSM_OPS_H
#include "render_state_flush.h"

/* ARMv7 RenderStateManager methods adjacent to SetSamplerState/Flush:
 *   SetRenderState  @ 0x167e64 (144B)
 *   GetRenderState  @ 0x167f8c (20B)
 *   GetSamplerState @ 0x167fa0 (44B)
 *   Force           @ 0x168294 (56B)
 * Pinned ELF: ~/cally-oracle/libyoyo.so sha256 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a
 */
void rsm_set_render_state(RenderStateManager *self, uint32_t state, uint32_t value);
uint32_t rsm_get_render_state(const RenderStateManager *self, uint32_t state);
uint32_t rsm_get_sampler_state(const RenderStateManager *self, uint32_t stage, uint32_t state);
void rsm_force(RenderStateManager *self);
#endif
