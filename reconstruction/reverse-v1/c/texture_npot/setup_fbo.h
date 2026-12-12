#ifndef CALLY_SETUP_FBO_H
#define CALLY_SETUP_FBO_H
#include "graphics_create.h"
extern volatile int g_UsingGL2;
extern volatile uint8_t g_SupportPackedDepthStencil,g_SupportDepthStencilAttachment;
extern volatile uint8_t g_Support24bitDepth,g_SupportSeparate8bitStencil;
extern volatile int old_view_port_x,old_view_port_y,old_view_port_w,old_view_port_h;
extern volatile uint32_t g_CurrentFrameBuffer;
extern volatile struct DebugSite { const char *file; int line; } g_DBG_context;
extern void fbo_log(const char *,...);
extern void (*FuncPtr_glBindTexture)(unsigned,unsigned);
extern void (*FuncPtr_glTexParameterf)(unsigned,unsigned,float);
extern void (*FuncPtr_glViewport)(int,int,int,int),(*FuncPtr_glScissor)(int,int,int,int);
extern void (*FuncPtr_glClearColor)(float,float,float,float),(*FuncPtr_glClearDepthf)(float);
extern void (*FuncPtr_glDisable)(unsigned),(*FuncPtr_glClear)(unsigned),(*FuncPtr_glEnable)(unsigned);
#define GL_PAIR(ret,name,params) extern ret (*FuncPtr_gl##name) params, (*FuncPtr_gl##name##OES) params
GL_PAIR(void,GenFramebuffers,(int,uint32_t *));
GL_PAIR(void,GenRenderbuffers,(int,uint32_t *));
GL_PAIR(void,BindFramebuffer,(unsigned,unsigned));
GL_PAIR(void,BindRenderbuffer,(unsigned,unsigned));
GL_PAIR(void,FramebufferTexture2D,(unsigned,unsigned,unsigned,unsigned,int));
GL_PAIR(void,FramebufferRenderbuffer,(unsigned,unsigned,unsigned,unsigned));
GL_PAIR(void,RenderbufferStorage,(unsigned,unsigned,int,int));
GL_PAIR(unsigned,CheckFramebufferStatus,(unsigned));
#undef GL_PAIR
void dbg_bind_framebuffer(uint32_t id);
#endif
