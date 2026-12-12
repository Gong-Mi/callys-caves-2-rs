#include <stdint.h>
#include "size_inputs.h"
extern volatile int32_t texture_limit;
extern int32_t size_for(int32_t);
extern int32_t max_size(void);
int32_t output[1 + 3 * (sizeof(pairs) / sizeof(*pairs))];

int drive(void) {
    unsigned k = 0;
    output[k++] = max_size();
    for (unsigned i = 0; i < sizeof(pairs)/sizeof(*pairs); ++i) {
        texture_limit = pairs[i][0];
        output[k++] = max_size();
        output[k++] = size_for(pairs[i][1]);
        output[k++] = texture_limit;
    }
    return sizeof(output);
}
