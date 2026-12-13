#include "set_sampler_state.h"

#include <stddef.h>

uint32_t g_TextureFilterMag[8];
uint32_t g_TextureFilterMin[8];
uint32_t g_TextureWrapModeU[8];
uint32_t g_TextureWrapModeV[8];
uint32_t g_TextureFilterMip[8];
float g_TextureMinMip[8];
float g_TextureMaxMip[8];
float g_TextureMipBias[8];
uint32_t g_TextureMaxAniso[8];

volatile uint32_t wl72_sss_a_update_calls;
volatile uint32_t wl72_sss_a_update_stage;

__attribute__((noinline)) void update_settings(int stage)
{
    ++wl72_sss_a_update_calls;
    wl72_sss_a_update_stage = (uint32_t)stage;
}

__attribute__((noinline)) void *memcpy(void *destination, const void *source,
                                       size_t size)
{
    unsigned char *dst = (unsigned char *)destination;
    const unsigned char *src = (const unsigned char *)source;
    size_t index;

    for (index = 0; index < size; ++index)
        dst[index] = src[index];
    return destination;
}
