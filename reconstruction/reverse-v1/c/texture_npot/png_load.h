#include <stdint.h>
#include <stddef.h>
typedef struct {
    uint32_t format, width, height, opaque, flags, id, other[5];
    uint32_t encoded;
    int length;
    uint32_t next;
} FileTexture;
_Static_assert(offsetof(FileTexture, encoded)==44 && sizeof(FileTexture)==56,"ARM32 file texture");
extern volatile uint32_t texture_scale;
extern void (*gen)(int,uint32_t *);
extern void (*bind2d)(unsigned,uint32_t);
extern void (*upload)(int,int,int,int,int,int,int,int,void *);
void *read_png(uint32_t,int,int *,int *,int);
void invalidate(void);
void generate(FileTexture *,int,int,int,void *);
void release_png(void);
void log_failure(void);
uint32_t load_png(FileTexture *,int);
