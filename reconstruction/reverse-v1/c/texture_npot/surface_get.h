#ifndef CALLY_SURFACE_GET_H
#define CALLY_SURFACE_GET_H
#include <stdint.h>
#include <stddef.h>
typedef struct { uint32_t opaque; int texture_index; uint32_t word8,word12; } SurfacePrefix;
typedef struct SurfaceNode {
    uint32_t opaque;
    struct SurfaceNode *next;
    int key;
    SurfacePrefix *value;
} SurfaceNode;
typedef struct { SurfaceNode *first; uint32_t opaque; } SurfaceBucket;
typedef struct { SurfaceBucket *buckets; uint32_t mask,opaque; } SurfaceMap;
_Static_assert(sizeof(SurfaceMap)==12 && sizeof(SurfaceBucket)==8,"ARM32 surface map");
_Static_assert(offsetof(SurfaceNode,next)==4 && offsetof(SurfaceNode,key)==8 &&
               offsetof(SurfaceNode,value)==12,"ARM32 node prefix");
extern SurfaceMap g_surfaces;
SurfacePrefix *surface_get(int key);
int surface_exists(int key);
#endif
