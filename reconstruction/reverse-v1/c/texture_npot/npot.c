/* Semantic C model, not a claim about the original C++ type spelling.
 * ARMv7: _IsPowerOfTwo 0x180ad0; _SetTextureNPOTFlags 0x180aec.
 * Only the three accessed words of Texture are identified. */
#include <stdint.h>
#include <stddef.h>
struct TexturePrefix {
    uint32_t unknown0, width, height, unknown12, flags;
};
_Static_assert(offsetof(struct TexturePrefix, flags) == 16, "flags");

__attribute__((noinline)) _Bool power(int32_t value) {
    uint32_t bits = (uint32_t)value;
    return bits != 0 && (bits & (bits - 1u)) == 0;
}

void mark(volatile struct TexturePrefix *t) {
    if (!power((int32_t)t->width) || !power((int32_t)t->height))
        t->flags |= 4u;
}
