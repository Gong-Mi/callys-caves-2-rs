#ifndef CALly_UPDATE_CURRENT_SETTINGS_H
#define CALly_UPDATE_CURRENT_SETTINGS_H
#include <stdint.h>
#include "life.h"

/* ARMv7 UpdateCurrentTextureSettings(int) @ 0x180ed4..0x180f98 (196B).
 * Pinned ELF: ~/cally-oracle/libyoyo.so sha256 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a
 * Static bindings verified by update_current_settings_bindings.py. */
extern volatile int g_UsingGL2;                        /* 0x3f26dc */
extern volatile uint32_t g_CurrActiveTexture;          /* 0x4a2f20 */
extern TextureWords *volatile g_pBlankTexture;         /* used by invalidate_texture.c */
extern TextureWords *volatile _pLastActualTexture;     /* 0x4a2f24 */
extern TextureWords *volatile _pLastTexture[8];        /* 0x4a2f28 */
extern void (*FuncPtr_glActiveTexture)(uint32_t);      /* 0x479ac0 */

void update_settings(int stage);
#endif
