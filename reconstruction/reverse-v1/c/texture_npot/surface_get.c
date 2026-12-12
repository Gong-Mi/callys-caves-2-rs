/* ARMv7 0x170f48 / 0x1714c0. Bucket selection uses only the masked bits;
 * the key comparison uses the entire word. No texture active-byte test. */
#include "surface_get.h"
SurfacePrefix *surface_get(int key) {
    uint32_t index=(uint32_t)key & g_surfaces.mask;
    SurfaceNode *node=g_surfaces.buckets[index].first;
    for (;node;node=node->next) {
        if (node->key==key) return node->value;
    }
    return 0;
}
int surface_exists(int key) {
    return surface_get(key)!=0;
}
