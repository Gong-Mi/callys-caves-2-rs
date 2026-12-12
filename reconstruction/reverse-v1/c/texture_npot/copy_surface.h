#include <stdint.h>
#include <stddef.h>
typedef struct {
    uint32_t format;
    int width, height;
    uint32_t opaque[7];
    uint32_t *pixels;
} SurfacePrefix;
_Static_assert(offsetof(SurfacePrefix, pixels)==0x28, "32-bit texture prefix");
void *clear_bytes(void *, int, unsigned);
void *copy_bytes(void *, const void *, unsigned);
void create_if_invalid(SurfacePrefix *, int, int);
void finish_log(void);
int copy_surface(SurfacePrefix *, int, int, int, const uint32_t *);
