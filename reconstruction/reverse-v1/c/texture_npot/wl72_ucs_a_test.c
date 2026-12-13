#include "update_current_settings.h"

volatile int g_UsingGL2;
volatile uint32_t g_CurrActiveTexture;
TextureWords *volatile g_pBlankTexture;
TextureWords *volatile _pLastActualTexture;
TextureWords *volatile _pLastTexture[8];

volatile uint32_t wl72_ucs_a_settings_calls;
volatile uint32_t wl72_ucs_a_active_calls;
volatile uint32_t wl72_ucs_a_active_arg;
volatile int wl72_ucs_a_mutate_gl2_first_settings;
volatile int wl72_ucs_a_gl2_after_first_settings;
volatile int wl72_ucs_a_mutate_active_stage;
volatile uint32_t wl72_ucs_a_active_stage_after_callback;

__attribute__((noinline)) void settings(void)
{
    ++wl72_ucs_a_settings_calls;
    if (wl72_ucs_a_settings_calls == 1 && wl72_ucs_a_mutate_gl2_first_settings != 0)
        g_UsingGL2 = wl72_ucs_a_gl2_after_first_settings;
}

__attribute__((noinline)) static void wl72_ucs_a_active_stub(uint32_t texture_unit)
{
    ++wl72_ucs_a_active_calls;
    wl72_ucs_a_active_arg = texture_unit;
    if (wl72_ucs_a_mutate_active_stage != 0)
        g_CurrActiveTexture = wl72_ucs_a_active_stage_after_callback;
}

void (*FuncPtr_glActiveTexture)(uint32_t) = wl72_ucs_a_active_stub;
