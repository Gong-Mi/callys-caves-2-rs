#ifndef SURFACE_RESIZE_H
#define SURFACE_RESIZE_H
int gr_texture_free_only(int surface);
int surface_create(int width, int height, int surface);
int surface_resize(int surface, int width, int height);
#endif
