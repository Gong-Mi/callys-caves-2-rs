#include "graphics_render_state.h"

#include <stdint.h>

/* State globals are the exact named dynsym objects consumed by the original. */
extern uint32_t g_UsingGL2;
extern uint32_t g_RenderTargetActive;
extern uint8_t g_ZEnable;
extern uint8_t g_AlphaTestEnable;
extern uint8_t g_FogState;
extern uint8_t g_LightingEnable;
extern uint32_t g_ColourWriteEnable;
extern uint32_t g_CullMode;
extern uint32_t g_AlphaRef;
extern uint32_t g_SrcFIX;
extern uint32_t g_DestFIX;
extern uint32_t g_SrcBlend;
extern uint32_t g_DestBlend;
extern uint32_t g_StencilPass;
extern uint32_t g_StencilFail;
extern uint32_t g_StencilZFail;
extern uint32_t g_StencilRef;
extern uint32_t g_StencilFunc;
extern uint32_t g_StencilMask;
extern float g_FogStart;
extern float g_FogEnd;
extern float g_FogCol[4];

/* GL entry points are function-pointer slots in the original .dynsym. */
typedef void (*gl_enum_fn)(uint32_t);
typedef void (*gl_bool_fn)(uint32_t);
typedef void (*gl_alpha_fn)(uint32_t, float);
typedef void (*gl_two_enum_fn)(uint32_t, uint32_t);
typedef void (*gl_stencil_func_fn)(uint32_t, int32_t, uint32_t);
typedef void (*gl_stencil_op_fn)(uint32_t, uint32_t, uint32_t);
typedef void (*gl_color_mask_fn)(uint32_t, uint32_t, uint32_t, uint32_t);
typedef void (*gl_fogfv_fn)(uint32_t, const float *);
typedef void (*gl_hint_fn)(uint32_t, uint32_t);

extern gl_enum_fn FuncPtr_glEnable;
extern gl_enum_fn FuncPtr_glDisable;
extern gl_enum_fn FuncPtr_glShadeModel;
extern gl_bool_fn FuncPtr_glDepthMask;
extern gl_alpha_fn FuncPtr_glAlphaFunc;
extern gl_two_enum_fn FuncPtr_glBlendFunc;
extern gl_enum_fn FuncPtr_glDepthFunc;
extern gl_enum_fn FuncPtr_glFrontFace;
extern gl_alpha_fn FuncPtr_glFogf;
extern gl_fogfv_fn FuncPtr_glFogfv;
extern gl_hint_fn FuncPtr_glHint;
extern gl_color_mask_fn FuncPtr_glColorMask;
extern gl_stencil_func_fn FuncPtr_glStencilFunc;
extern gl_stencil_op_fn FuncPtr_glStencilOp;
extern gl_enum_fn FuncPtr_glStencilMask;

#define GL_BLEND 0x0BE2U
#define GL_CULL_FACE 0x0B44U
#define GL_DEPTH_TEST 0x0B71U
#define GL_ALPHA_TEST 0x0BC0U
#define GL_STENCIL_TEST 0x0B90U
#define GL_FOG 0x0B60U
#define GL_FOG_DENSITY 0x0B62U
#define GL_FOG_START 0x0B63U
#define GL_FOG_END 0x0B64U
#define GL_FOG_MODE 0x0B65U
#define GL_FOG_COLOR 0x0B66U
#define GL_LIGHTING 0x0B50U
#define GL_GREATER 0x0204U
#define GL_FOG_HINT 0x0C54U
#define GL_DONT_CARE 0x1100U
#define GL_FLAT 0x1D00U
#define GL_SMOOTH 0x1D01U

static float float_from_bits(uint32_t bits)
{
    union {
        uint32_t u;
        float f;
    } value;

    value.u = bits;
    return value.f;
}

static void set_capability(uint32_t capability, uint32_t enabled)
{
    if (enabled != 0U)
        FuncPtr_glEnable(capability);
    else
        FuncPtr_glDisable(capability);
}

static uint32_t convert_blend(uint32_t blend, uint32_t *fixed_out)
{
    static const uint32_t values[10] = {
        0x00000001U, 0x00000300U, 0x00000301U, 0x00000302U, 0x00000303U,
        0x00000304U, 0x00000305U, 0x00000306U, 0x00000307U, 0x00000308U
    };

    *fixed_out = UINT32_MAX;
    if (blend < 2U || blend > 11U)
        return 0U;
    return values[blend - 2U];
}

static uint32_t convert_comparison(uint32_t comparison)
{
    /* Shared original pool B=0x35db54, comparison table at B+0x28 (B[10..16]). */
    static const uint32_t values[7] = {
        0x0200U, 0x0201U, 0x0202U, 0x0203U, 0x0204U, 0x0205U, 0x0206U
    };

    if (comparison < 1U || comparison > 7U)
        return 0x0207U;
    return values[comparison - 1U];
}

static uint32_t convert_stencil_op(uint32_t operation)
{
    static const uint32_t values[7] = {
        0x0000U, 0x1E01U, 0x1E02U, 0x1E03U, 0x150AU, 0x1E02U, 0x1E03U
    };

    if (operation < 2U || operation > 8U)
        return 0x1E00U;
    return values[operation - 2U];
}

static uint32_t convert_fog_mode(uint32_t mode)
{
    static const uint32_t values[3] = {
        0x00000000U, 0x45000000U, 0x45001000U
    };

    if (mode > 2U)
        return 0x46180400U;
    return values[mode];
}

static uint32_t convert_cull(uint32_t mode)
{
    if (mode == 1U)
        return (g_RenderTargetActive == 1U) ? 0x0901U : 0x0900U;
    if (mode == 2U)
        return (g_RenderTargetActive == 1U) ? 0x0900U : 0x0901U;
    return UINT32_MAX;
}

static void apply_stencil_operation(void)
{
    FuncPtr_glStencilOp(convert_stencil_op(g_StencilFail),
                        convert_stencil_op(g_StencilZFail),
                        convert_stencil_op(g_StencilPass));
}

static void apply_stencil_function(void)
{
    FuncPtr_glStencilFunc(convert_comparison(g_StencilFunc),
                          (int32_t)g_StencilRef, g_StencilMask);
}

void graphics_render_state(uint32_t state, uint32_t value)
{
    switch (state) {
    case 1U:
        g_ZEnable = (uint8_t)(value != 0U);
        set_capability(GL_DEPTH_TEST, value);
        break;

    case 3U:
        if (g_UsingGL2 == 0U)
            FuncPtr_glShadeModel(value == 1U ? GL_FLAT : GL_SMOOTH);
        break;

    case 4U:
        FuncPtr_glDepthMask(value != 0U ? 1U : 0U);
        break;

    case 5U:
        g_AlphaTestEnable = (uint8_t)(value != 0U);
        if (g_UsingGL2 == 0U)
            set_capability(GL_ALPHA_TEST, value);
        break;

    case 6U:
        g_SrcBlend = convert_blend(value, &g_SrcFIX);
        FuncPtr_glBlendFunc(g_SrcBlend, g_DestBlend);
        break;

    case 7U:
        g_DestBlend = convert_blend(value, &g_DestFIX);
        FuncPtr_glBlendFunc(g_SrcBlend, g_DestBlend);
        break;

    case 8U: {
        uint32_t front_face;

        g_CullMode = value;
        front_face = convert_cull(value);
        if (front_face == UINT32_MAX) {
            FuncPtr_glDisable(GL_CULL_FACE);
        } else {
            FuncPtr_glEnable(GL_CULL_FACE);
            FuncPtr_glFrontFace(front_face);
        }
        break;
    }

    case 9U:
        FuncPtr_glDepthFunc(convert_comparison(value));
        break;

    case 10U:
        g_AlphaRef = value;
        if (g_UsingGL2 == 0U)
            FuncPtr_glAlphaFunc(GL_GREATER, (float)value / 255.0f);
        break;

    case 11U:
        if (g_UsingGL2 == 0U)
            FuncPtr_glAlphaFunc(convert_comparison(value),
                                (float)(int32_t)g_AlphaRef / 255.0f);
        break;

    case 12U:
        set_capability(GL_BLEND, value);
        break;

    case 13U:
        g_FogState = (uint8_t)(value != 0U);
        if (g_UsingGL2 == 0U) {
            FuncPtr_glHint(GL_FOG_HINT, GL_DONT_CARE);
            FuncPtr_glFogf(GL_FOG_DENSITY, 1.0f);
            set_capability(GL_FOG, value);
        }
        break;

    case 15U:
        g_FogCol[0] = (float)(value & 0xFFU) * 0x1.010102p-8f;
        g_FogCol[1] = (float)((value >> 8) & 0xFFU) * 0x1.010102p-8f;
        g_FogCol[2] = (float)((value >> 16) & 0xFFU) * 0x1.010102p-8f;
        g_FogCol[3] = 1.0f;
        if (g_UsingGL2 == 0U)
            FuncPtr_glFogfv(GL_FOG_COLOR, g_FogCol);
        break;

    case 16U:
        if (g_UsingGL2 == 0U)
            FuncPtr_glFogf(GL_FOG_MODE, float_from_bits(convert_fog_mode(value)));
        break;

    case 17U:
        g_FogStart = float_from_bits(value);
        if (g_UsingGL2 == 0U)
            FuncPtr_glFogf(GL_FOG_START, g_FogStart);
        break;

    case 18U:
        g_FogEnd = float_from_bits(value);
        if (g_UsingGL2 == 0U)
            FuncPtr_glFogf(GL_FOG_END, g_FogEnd);
        break;

    case 21U:
        g_LightingEnable = (uint8_t)(value != 0U);
        if (g_UsingGL2 == 0U)
            set_capability(GL_LIGHTING, value);
        break;

    case 24U:
        g_ColourWriteEnable = value;
        FuncPtr_glColorMask(value & 1U, (value >> 1) & 1U,
                            (value >> 2) & 1U, (value >> 3) & 1U);
        break;

    case 25U:
        set_capability(GL_STENCIL_TEST, value);
        break;

    case 26U:
        g_StencilFail = value;
        apply_stencil_operation();
        break;

    case 27U:
        g_StencilZFail = value;
        apply_stencil_operation();
        break;

    case 28U:
        g_StencilPass = value;
        apply_stencil_operation();
        break;

    case 29U:
        g_StencilFunc = value;
        FuncPtr_glStencilFunc(convert_comparison(value),
                              (int32_t)g_StencilRef, g_StencilMask);
        break;

    case 30U:
        g_StencilRef = value;
        apply_stencil_function();
        break;

    case 31U:
        g_StencilMask = value;
        apply_stencil_function();
        break;

    case 32U:
        FuncPtr_glStencilMask(value);
        break;

    case 2U:
    case 14U:
    case 19U:
    case 20U:
    case 22U:
    case 23U:
    default:
        /* The original dispatch table sends these values to its pop/return. */
        break;
    }
}
