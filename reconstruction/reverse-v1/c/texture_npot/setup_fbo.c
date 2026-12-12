/* ARMv7 0x1814a0 and 0x1805b4. GL dispatch cells are external providers. */
#include "setup_fbo.h"
#define GL(name) (g_UsingGL2==1 ? FuncPtr_gl##name : FuncPtr_gl##name##OES)
enum { TEX=0xde1, FB=0x8d40, RB=0x8d41, DEPTH=0x8d00, STENCIL=0x8d20 };
static const char origin[]="jni/../jni/yoyo/../../../Files/Graphics_API/CommonOpenGL/TexturesM.cpp";

void dbg_bind_framebuffer(uint32_t id) {
    if (id==UINT32_MAX)
        fbo_log("File: %s\n, Line: %d\n\n",g_DBG_context.file,g_DBG_context.line);
    GL(BindFramebuffer)(FB,id);
}

void setup_fbo(Texture *t,int w,int h) {
    if (!t || t->handles[0]==UINT32_MAX) return;
    FuncPtr_glBindTexture(TEX,t->handles[0]);
    FuncPtr_glTexParameterf(TEX,0x2801,9729.0f);
    FuncPtr_glTexParameterf(TEX,0x2800,9729.0f);
    FuncPtr_glTexParameterf(TEX,0x2802,33071.0f);
    FuncPtr_glTexParameterf(TEX,0x2803,33071.0f);
    GL(GenFramebuffers)(1,&t->handles[1]);
    g_DBG_context.file=origin;
    g_DBG_context.line=0x443;
    dbg_bind_framebuffer(t->handles[1]);
    GL(FramebufferTexture2D)(FB,0x8ce0,TEX,t->handles[0],0);
    GL(GenRenderbuffers)(1,&t->handles[2]);
    GL(BindRenderbuffer)(RB,t->handles[2]);
    if (g_SupportPackedDepthStencil) {
        GL(RenderbufferStorage)(RB,0x88f0,w,h);
        GL(BindRenderbuffer)(RB,0);
        if (g_SupportDepthStencilAttachment) {
            GL(FramebufferRenderbuffer)(FB,0x821a,RB,t->handles[2]);
        } else {
            GL(FramebufferRenderbuffer)(FB,DEPTH,RB,t->handles[2]);
            GL(FramebufferRenderbuffer)(FB,STENCIL,RB,t->handles[2]);
        }
    } else {
        GL(RenderbufferStorage)(RB,g_Support24bitDepth ? 0x81a6 : 0x81a5,w,h);
        GL(BindRenderbuffer)(RB,0);
        GL(FramebufferRenderbuffer)(FB,DEPTH,RB,t->handles[2]);
        if (g_SupportSeparate8bitStencil) {
            GL(GenRenderbuffers)(1,&t->handles[3]);
            fbo_log("StencilID: %d\n",t->handles[3]);
            GL(BindRenderbuffer)(RB,t->handles[3]);
            GL(RenderbufferStorage)(RB,0x8d48,w,h);
            GL(BindRenderbuffer)(RB,0);
            GL(FramebufferRenderbuffer)(FB,STENCIL,RB,t->handles[3]);
        }
    }
    FuncPtr_glViewport(0,0,w,h);
    FuncPtr_glScissor(0,0,w,h);
    FuncPtr_glClearColor(0,0,0,0);
    FuncPtr_glClearDepthf(1.0f);
    FuncPtr_glDisable(0xc11);
    FuncPtr_glClear(0x4500);
    FuncPtr_glEnable(0xc11);
    FuncPtr_glViewport(old_view_port_x,old_view_port_y,old_view_port_w,old_view_port_h);
    FuncPtr_glScissor(old_view_port_x,old_view_port_y,old_view_port_w,old_view_port_h);
    unsigned status=GL(CheckFramebufferStatus)(FB);
    if (status!=0x8cd5)
        fbo_log("CreateTexture(): Ooops frame buffer Kaput(1) 0x%04x (%d)\n",status,status);
    g_DBG_context.line=0x48b;
    g_DBG_context.file=origin;
    dbg_bind_framebuffer(g_CurrentFrameBuffer);
}
