/* Semantic C intermediate for GetPOW2Size and Graphics::GetMaxTextureSize.
 * Preserve the signed comparisons but shift unsigned bits (no signed overflow).
 * The original has no termination guarantee for n > 2^30 and cap >= 2^30.
 * This is a differential model, not an input sanitizing production API. */
#include <stdint.h>
volatile int32_t texture_limit = 2048;

int32_t max_size(void) {
    return texture_limit;
}

int32_t size_for(int32_t n) {
    const int32_t cap = texture_limit;
    if (cap <= 0) return cap;
    uint32_t v = 1;
    while ((int32_t)v < n) {
        v <<= 1;
        if ((int32_t)v > cap) return cap;
    }
    return (int32_t)v;
}
