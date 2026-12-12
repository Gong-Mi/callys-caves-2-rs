/* Bare Linux harness. The linked guest contains no libc or Android loader. */
#include <stdint.h>
#include "vectors.h"
#ifdef ORIGINAL
extern uint32_t original_power(int32_t);
extern void original_mark(void *);
#define power original_power
#define mark original_mark
#else
struct TexturePrefix;
extern _Bool power(int32_t);
extern void mark(volatile struct TexturePrefix *);
#endif

uint32_t output[OUTPUT_WORDS];
int drive(void) {
    unsigned pos = 0;
    for (unsigned i = 0; i < sizeof(values)/sizeof(*values); ++i)
        output[pos++] = power((int32_t)values[i]);
    for (unsigned i = 0; i < sizeof(inputs)/sizeof(*inputs); ++i) {
        uint32_t *p = output + pos;
        for (unsigned j = 0; j < 16; ++j) ((volatile uint32_t *)p)[j] = 0x5a5a5a5au;
        p[5] = inputs[i][0]; p[6] = inputs[i][1]; p[8] = inputs[i][2];
        mark((void *)(p + 4));
        pos += 16;
    }
    return pos * sizeof(uint32_t);
}
