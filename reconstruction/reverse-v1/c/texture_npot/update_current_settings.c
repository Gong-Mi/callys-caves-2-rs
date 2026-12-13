#include "update_current_settings.h"

extern void settings(void);

void update_settings(int stage)
{
    uint32_t requested_stage = (uint32_t)stage;
    int using_gl2 = g_UsingGL2;

    if (using_gl2 == 0) {
        if (_pLastTexture[0] == NULL)
            return;
        if (_pLastActualTexture == NULL)
            return;
        settings();
        using_gl2 = g_UsingGL2;
    }

    if (using_gl2 != 1)
        return;

    if (g_CurrActiveTexture != requested_stage) {
        g_CurrActiveTexture = requested_stage;
        FuncPtr_glActiveTexture(requested_stage + UINT32_C(0x84c0));
        requested_stage = g_CurrActiveTexture;
    }

    if (_pLastTexture[requested_stage] == NULL)
        return;

    settings();
}
