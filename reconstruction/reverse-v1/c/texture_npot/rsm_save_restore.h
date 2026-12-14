#ifndef CALLY_RSM_SAVE_RESTORE_H
#define CALLY_RSM_SAVE_RESTORE_H
#include "render_state_flush.h"
#include "rsm_ops.h"

/* ARMv7 RenderStateManager state-stack and serialization methods:
 *   SaveStates          @ 0x167fcc (132B)
 *   RestoreStates       @ 0x168050 (228B)
 *   WriteStatesToBuffer @ 0x1682cc (36B)
 * Pinned ELF: ~/cally-oracle/libyoyo.so sha256 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a
 */
#define RSM_STATE_STACK_OFFSET  0x3b8u
#define RSM_STACK_ENTRY_STRIDE  0x1d0u
#define RSM_STATE_STACK_DEPTH   32u
#define RSM_STACK_INDEX_OFFSET  0x3db8u
#define RSM_FULL_SIZE           0x3dbcu

void rsm_save_states(RenderStateManager *self);
void rsm_restore_states(RenderStateManager *self);
uint32_t rsm_write_states_to_buffer(const RenderStateManager *self, void *buffer);
#endif
