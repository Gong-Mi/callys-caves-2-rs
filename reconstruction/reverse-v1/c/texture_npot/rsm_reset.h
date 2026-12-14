#ifndef CALLY_RSM_RESET_H
#define CALLY_RSM_RESET_H
#include "render_state_flush.h"

/* ARMv7 RenderStateManager lifecycle methods:
 *   Reset  @ 0x167c34 (540B)
 *   C1/C2  @ 0x167e50 (20B)
 * Pinned ELF: ~/cally-oracle/libyoyo.so sha256 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a
 */
void rsm_reset(RenderStateManager *self);
RenderStateManager *rsm_ctor(RenderStateManager *self);
#endif
