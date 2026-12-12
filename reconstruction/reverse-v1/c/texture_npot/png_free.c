/* ARMv7 FreePNG@0x189b3c and FreePNGFile@0x18a518.
 * 32-bit semantic intermediate; callback/delete effects are caller supplied. */
#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint8_t state, pad[3];
    void *data;
    int length;
    int width, height;
    void *png, *info, *end;
    void *pixels;
    void **rows;
} PNGFile;
#if UINTPTR_MAX == UINT32_MAX
_Static_assert(sizeof(PNGFile)==40 && offsetof(PNGFile,pixels)==32 &&
               offsetof(PNGFile,rows)==36, "ARM32 yyPNGFile layout");
#endif

extern void png_destroy_read_struct(void **png, void **info, void **end);
extern void delete_array(void *p);
extern void delete_scalar(void *p);
extern PNGFile *volatile current_png;

void free_png(PNGFile *f) {
    png_destroy_read_struct(&f->png, &f->info, &f->end);
    if (f->pixels) delete_array(f->pixels);
    if (f->rows) delete_array(f->rows);
}

void free_png_file(void) {
    PNGFile *f = current_png;
    if (!f) return;
    free_png(f);
    /* Reload after callbacks: png destruction may replace this cache slot. */
    delete_scalar(current_png);
    current_png = 0;
}
