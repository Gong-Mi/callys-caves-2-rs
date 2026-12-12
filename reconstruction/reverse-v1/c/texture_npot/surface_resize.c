/* ARMv7 0x171b68. MVN followed by LSR #31 tests for a nonnegative ID. */
#include "surface_resize.h"

int surface_resize(int surface, int width, int height) {
    if (!gr_texture_free_only(surface)) return 0;
    int created = surface_create(width, height, surface);
    return created >= 0;
}
