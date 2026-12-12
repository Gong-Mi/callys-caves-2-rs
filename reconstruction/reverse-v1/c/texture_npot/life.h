#include <stdint.h>
#include <stddef.h>
typedef struct {
    uint32_t prefix[4], flags, texture, frame, depth0, depth1, rest[5];
} TextureWords;
_Static_assert(sizeof(TextureWords)==56 && offsetof(TextureWords, texture)==20, "ARM32");
typedef void (*Delete)(int, uint32_t *);
extern Delete del_tex, del_fb, del_rb, del_fb_oes, del_rb_oes;
extern volatile int gl2;
void create(TextureWords *, int, int);
void flush(TextureWords *);
void ensure(TextureWords *, int, int);
