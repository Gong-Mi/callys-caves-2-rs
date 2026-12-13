#ifndef CALly_CURRENT_SETTINGS_H
#define CALly_CURRENT_SETTINGS_H
#include <stdint.h>
#include "life.h"

/* ARMv7 _SetCurrentTextureSettings @ 0x180b28..0x180ed4 (940B).
 * Pinned ELF: ~/cally-oracle/libyoyo.so sha256 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a
 * Declarations match invalidate_texture.c so both TUs can link directly. */
extern volatile uint32_t g_CurrActiveTexture;          /* 0x4a2f20 */
extern TextureWords *volatile _pLastTexture[8];        /* 0x4a2f28 (+0x10 flags) */
extern uint32_t g_TextureFilterMag[8];                 /* 0x3f286c */
extern uint32_t g_TextureFilterMin[8];                 /* 0x3f284c */
extern uint32_t g_TextureFilterMip[8];                 /* 0x3f282c */
extern uint32_t g_TextureWrapModeU[8];                 /* 0x3f280c */
extern uint32_t g_TextureWrapModeV[8];                 /* 0x3f27ec */
extern uint32_t g_TextureMaxAniso[8];                  /* 0x3f27ac */
extern float    g_TextureMinMip[8];                    /* 0x4a23d0 */
extern float    g_TextureMaxMip[8];                    /* 0x3f27cc */
extern float    g_TextureMipBias[8];                   /* 0x4a23b0 */
extern uint8_t  g_SupportAniso;                        /* 0x4a2119 */
extern uint8_t  g_SupportLODBiasExt;                   /* 0x4a211a */
extern uint8_t  g_SupportLODBias;                      /* 0x4a211b */
extern uint8_t  g_SupportMinMaxLOD;                    /* 0x4a211c */
extern int32_t  g_MaxAniso;                            /* 0x3f26cc */
extern float    g_MaxLODBias;                          /* 0x3f26d0 */

typedef void (*GlTexParameterf)(uint32_t target, uint32_t pname, float param);
typedef void (*GlTexEnvf)(uint32_t target, uint32_t pname, float param);
extern GlTexParameterf FuncPtr_glTexParameterf;        /* 0x479bc0 */
extern GlTexEnvf       FuncPtr_glTexEnvf;              /* 0x479ba0 */

void settings(void);
#endif
