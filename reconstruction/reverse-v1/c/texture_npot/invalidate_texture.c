/* ARMv7 _InvalidateTextureState 0x182598. IDs index the original eight stages. */
#include "life.h"
extern volatile int g_UsingGL2;
extern volatile uint32_t g_CurrActiveTexture, g_numTextureSwaps;
extern TextureWords *volatile g_pBlankTexture, *volatile _pLastActualTexture;
extern TextureWords *volatile _pLastTexture[8];
extern void (*FuncPtr_glDisable)(unsigned);
extern void (*FuncPtr_glBindTexture)(unsigned,unsigned);
extern void settings(void);

void invalidate(void) {
    int backend=g_UsingGL2;
    if (backend==0) {
        _pLastTexture[0]=0;
        _pLastActualTexture=0;
        FuncPtr_glDisable(0x0de1);
        backend=g_UsingGL2;
    }
    if (backend!=1) return;
    uint32_t stage=g_CurrActiveTexture;
    TextureWords *blank=g_pBlankTexture;
    if (_pLastTexture[stage]!=blank) ++g_numTextureSwaps;
    _pLastTexture[stage]=0;
    if (!blank) return;
    ensure(blank,0,-1);
    FuncPtr_glBindTexture(0x0de1,g_pBlankTexture->texture);
    settings();
}
