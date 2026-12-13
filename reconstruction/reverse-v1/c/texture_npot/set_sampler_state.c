#include "set_sampler_state.h"

#include <stddef.h>

extern void update_settings(int stage);

/* Original 0x1804bc `bxhi lr` is unsigned strict `stage > 8`, NOT `>= 8`.
 * Original execution proves stage == 8 is admitted: it stores value at
 * table_base + 0x20 (the adjacent global word, e.g. g_ColourWriteEnable for
 * Mag, g_TextureFilterMag[0] for Min, g_CullMode for MinMip) and still tail-calls
 * UpdateCurrentTextureSettings(8). Byte-base arithmetic yields the exact
 * 4-byte-aligned address without C array-subscript bounds UB. */
static void store_table_word(void *table, uint32_t stage, uint32_t value)
{
    uint32_t *dst = (uint32_t *)(void *)((unsigned char *)table + (size_t)stage * sizeof(value));
    *dst = value;
}

void set_sampler_state(int stage, uint32_t state, uint32_t value)
{
    if ((uint32_t)stage > 8U)
        return;

    switch (state) {
    case 0:
        store_table_word(g_TextureFilterMag, (uint32_t)stage, value);
        break;
    case 1:
        store_table_word(g_TextureFilterMin, (uint32_t)stage, value);
        break;
    case 2:
        store_table_word(g_TextureWrapModeU, (uint32_t)stage, value);
        break;
    case 3:
        store_table_word(g_TextureWrapModeV, (uint32_t)stage, value);
        break;
    case 4:
        store_table_word(g_TextureFilterMip, (uint32_t)stage, value);
        break;
    case 5:
        store_table_word(g_TextureMinMip, (uint32_t)stage, value);
        break;
    case 6:
        store_table_word(g_TextureMaxMip, (uint32_t)stage, value);
        break;
    case 7:
        store_table_word(g_TextureMipBias, (uint32_t)stage, value);
        break;
    case 8:
        store_table_word(g_TextureMaxAniso, (uint32_t)stage, value);
        break;
    default:
        /* Unknown states leave the tables alone but still refresh settings. */
        break;
    }

    update_settings(stage);
}
