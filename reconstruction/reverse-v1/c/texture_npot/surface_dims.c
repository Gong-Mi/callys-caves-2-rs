/* ARMv7 0x1714d4 / 0x171518 / 0x17155c. Width/height special-case
 * g_ApplicationSurface; other keys use the masked-bucket surface lookup. */
#include "surface_get.h"
extern volatile int g_ApplicationSurface;
extern volatile uint32_t g_ApplicationWidth, g_ApplicationHeight;

int surface_get_width(int key) {
    if (key==g_ApplicationSurface) return (int)g_ApplicationWidth;
    SurfacePrefix *surface=surface_get(key);
    return surface ? (int)surface->word8 : -1;
}

int surface_get_height(int key) {
    if (key==g_ApplicationSurface) return (int)g_ApplicationHeight;
    SurfacePrefix *surface=surface_get(key);
    return surface ? (int)surface->word12 : -1;
}

int surface_get_texture(int key) {
    SurfacePrefix *surface=surface_get(key);
    return surface ? surface->texture_index : -1;
}
