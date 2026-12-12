#ifndef CALLY_SURFACE_GET_H
#define CALLY_SURFACE_GET_H
#include <stdint.h>
#include <stddef.h>
typedef struct { int id, texture_index; uint32_t word8,word12; } SurfacePrefix;
typedef struct SurfaceNode {
    struct SurfaceNode *prev, *next;
    int key;
    SurfacePrefix *value;
} SurfaceNode;
typedef struct { SurfaceNode *first, *last; } SurfaceBucket;
typedef struct { SurfaceBucket *buckets; uint32_t mask,count; } SurfaceMap;
_Static_assert(sizeof(SurfaceNode)==16 && sizeof(SurfacePrefix)==16,"ARM32 surface allocation");
_Static_assert(sizeof(SurfaceMap)==12 && sizeof(SurfaceBucket)==8,"ARM32 surface map");
_Static_assert(offsetof(SurfaceNode,next)==4 && offsetof(SurfaceNode,key)==8 &&
               offsetof(SurfaceNode,value)==12,"ARM32 node prefix");
extern SurfaceMap g_surfaces;
SurfacePrefix *surface_get(int key);
int surface_exists(int key);
#endif
