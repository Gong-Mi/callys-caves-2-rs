#ifndef GRAPHICS_RENDER_STATE_H
#define GRAPHICS_RENDER_STATE_H

#include <stdint.h>

/*
 * ARMv7 Graphics::SetRenderState(eRenderState, unsigned int)
 * original: _ZN8Graphics14SetRenderStateE12eRenderStatej
 * ELF: libyoyo.so SHA-256 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a
 * body: VA 0x17fd24..0x1804a7 (1924 bytes, end-exclusive 0x1804a8)
 * Dispatch: (state - 1) <= 31, A32 PC+8 table base 0x17fd44; state 0
 * and state >32 return without side effects. States not listed below are
 * dispatch-table no-ops.
 *
 * State / dispatch target -> recovered effect / original GL calls:
 *  0 / default    no-op (default path)
 *  1 / 0x1802c4   g_ZEnable = !!value; enable/disable GL_DEPTH_TEST (0x0b71)
 *  2 / 0x17fdc4   no-op
 *  3 / 0x1801f4   if !g_UsingGL2: glShadeModel(value==1 ? GL_FLAT(0x1d00) : GL_SMOOTH(0x1d01))
 *  4 / 0x1801d4   glDepthMask(!!value)
 *  5 / 0x1801a4   g_AlphaTestEnable = !!value; if !g_UsingGL2 enable/disable GL_ALPHA_TEST (0x0bc0)
 *  6 / 0x180168   ConvertBlend(value,&g_SrcFIX); g_SrcBlend = result; glBlendFunc(g_SrcBlend,g_DestBlend)
 *  7 / 0x180128   ConvertBlend(value,&g_DestFIX); g_DestBlend = result; glBlendFunc(g_SrcBlend,g_DestBlend)
 *  8 / 0x1800e0   g_CullMode=value; value 1/2 selects glEnable(GL_CULL_FACE) plus
 *                 glFrontFace(0x0900/0x0901) according to g_UsingGL2; other values glDisable(GL_CULL_FACE)
 *  9 / 0x1800c4   glDepthFunc(ConvertComparison(value))
 * 10 / 0x180078   g_AlphaRef=value; if !g_UsingGL2 glAlphaFunc(GL_GREATER(0x0204),(float)value/255.0f)
 * 11 / 0x18002c   if !g_UsingGL2 glAlphaFunc(ConvertComparison(value),(float)(int32_t)g_AlphaRef/255.0f)
 * 12 / 0x180024   enable/disable GL_BLEND (0x0be2)
 * 13 / 0x17ffc4   g_FogState=!!value; if !g_UsingGL2 call in order:
 *                 glHint(GL_FOG_HINT(0x0c54),GL_DONT_CARE(0x1100), glFogf(GL_FOG_DENSITY(0x0b62),1.0f),
 *                 then enable/disable GL_FOG(0x0b60)
 * 14 / 0x17fdc4   no-op
 * 15 / 0x17fec0   g_FogCol={R,G,B}/255.0f, alpha=1.0f; if !g_UsingGL2 glFogfv(GL_FOG_COLOR(0x0b66),g_FogCol)
 * 16 / 0x17fe88   if !g_UsingGL2 glFogf(GL_FOG_MODE(0x0b65),float_from_bits(ConvertFogMode(value)))
 * 17 / 0x17fe50   g_FogStart receives value's raw 32-bit float representation; if !g_UsingGL2 glFogf(GL_FOG_START(0x0b63),same float)
 * 18 / 0x17fe18   g_FogEnd receives value's raw 32-bit float representation; if !g_UsingGL2 glFogf(GL_FOG_END(0x0b64),same float)
 * 19 / 0x17fdc4   no-op
 * 20 / 0x17fdc4   no-op
 * 21 / 0x17ff3c   g_LightingEnable=!!value; if !g_UsingGL2 enable/disable GL_LIGHTING (0x0b50)
 * 22 / 0x17fdc4   no-op
 * 23 / 0x17fdc4   no-op
 * 24 / 0x17fde8   g_ColourWriteEnable=value; glColorMask(value bit 0, bit 1, bit 2, bit 3)
 * 25 / 0x17fdc8   enable/disable GL_STENCIL_TEST (0x0b90)
 * 26 / 0x180394   g_StencilFail=value; glStencilOp(Convert(value),Convert(g_StencilZFail),Convert(g_StencilPass))
 * 27 / 0x180338   g_StencilZFail=value; glStencilOp(Convert(g_StencilFail),Convert(value),Convert(g_StencilPass))
 * 28 / 0x1803c8   g_StencilPass=value; glStencilOp(Convert(g_StencilFail),Convert(g_StencilZFail),Convert(value))
 * 29 / 0x1802f8   g_StencilFunc=value; glStencilFunc(ConvertComparison(value),g_StencilRef,g_StencilMask)
 * 30 / 0x180424   g_StencilRef=value; glStencilFunc(ConvertComparison(g_StencilFunc),g_StencilRef,g_StencilMask)
 * 31 / 0x17ff6c   g_StencilMask=value; glStencilFunc(ConvertComparison(g_StencilFunc),g_StencilRef,g_StencilMask)
 * 32 / 0x17ffac   glStencilMask(value)
 * 33 / default    no-op (default path)
 *
 * All global writes precede their corresponding GL call(s). Calls are through
 * the original FuncPtr_gl* data slots. The map preserves intentionally unusual
 * input transformations and does not substitute current GL state queries.
 */
void graphics_render_state(uint32_t state, uint32_t value);

#endif
