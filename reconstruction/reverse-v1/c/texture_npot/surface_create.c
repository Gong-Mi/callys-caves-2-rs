/* ARMv7 GR_Surface_Create 0x170f98. Semantic C, identifiable allocation seams. */
#include "surface_resize.h"
#include "surface_get.h"
extern volatile uint32_t next_surface;
extern volatile int g_ApplicationSurface;
extern volatile uint32_t g_ApplicationWidth,g_ApplicationHeight;
extern SurfacePrefix *new_surface(unsigned);
extern SurfaceNode *new_node(unsigned,const char *,int,int);
extern int create_empty(int,int,int,int,int);
extern void delete_surface(SurfacePrefix *);
extern void delete_node(SurfaceNode *);

int surface_create(int width,int height,int surface) {
    SurfacePrefix *s;
    if (surface>=0) {
        s=surface_get(surface);
        if (!s) return -1;
    } else {
        while (surface_get((int)next_surface)) ++next_surface;
        s=new_surface(sizeof(*s));
        int key=(int)next_surface++;
        s->id=key;
        s->texture_index=0;
        s->word8=s->word12=0;
        SurfaceBucket *bucket=&g_surfaces.buckets[(uint32_t)key & g_surfaces.mask];
        SurfaceNode *n=new_node(sizeof(*n),"jni/../jni/yoyo/../../../Tremor/../Platform/Hash.h",306,1);
        n->key=key;
        n->value=s;
        n->prev=bucket->first ? bucket->last : 0;
        if (bucket->first) bucket->last->next=n;
        else bucket->first=n;
        bucket->last=n;
        n->next=0;
        ++g_surfaces.count;
    }
    int handle=create_empty(width,height,1,0,4);
    if (handle>=0) {
        s->texture_index=handle;
        s->word8=width;
        s->word12=height;
        int id=s->id;
        if (id==g_ApplicationSurface) {
            g_ApplicationWidth=width;
            g_ApplicationHeight=height;
        }
        return id;
    }
    int id=s->id;
    if (id==g_ApplicationSurface) {
        g_ApplicationWidth=1;
        g_ApplicationHeight=1;
    }
    SurfaceBucket *bucket=&g_surfaces.buckets[(uint32_t)id & g_surfaces.mask];
    for (SurfaceNode *n=bucket->first;n;n=n->next) {
        if (n->key!=id) continue;
        if (n->prev) n->prev->next=n->next;
        else bucket->first=n->next;
        if (n->next) n->next->prev=n->prev;
        else bucket->last=n->prev;
        delete_surface(n->value);
        delete_node(n);
        --g_surfaces.count;
        break;
    }
    return -1;
}
