/* ARMv7 semantic reconstruction of _SetCurrentTextureSettings().
 * Original: libyoyo.so, VA 0x180b28..0x180ed4.
 * The volatile active-stage loads intentionally remain at their original
 * post-callback points; do not hoist them into a single cached stage. */
#include "current_settings.h"

#define TEX2D UINT32_C(0x0de1)
#define MAG_FILTER UINT32_C(0x2800)
#define MIN_FILTER UINT32_C(0x2801)
#define WRAP_S UINT32_C(0x2802)
#define WRAP_T UINT32_C(0x2803)
#define MAX_ANISO_EXT UINT32_C(0x84fe)
#define LOD_MIN UINT32_C(0x813a)
#define LOD_MAX UINT32_C(0x813b)
#define LOD_BIAS UINT32_C(0x8501)
#define TEXTURE_ENV UINT32_C(0x8500)

#define FLOAT_9728_BITS UINT32_C(0x46180000)
#define FLOAT_9729_BITS UINT32_C(0x46180400)
#define FLOAT_10497_BITS UINT32_C(0x46240400)
#define FLOAT_33071_BITS UINT32_C(0x47012f00)

/* Original 3x3 MIN_FILTER table at VA 0x35dbc0: 0x180c58 `add lr, pc, lr`
 * uses ARM PC = 0x180c60 (instruction + 8), NOT 0x180c58. */
static const int32_t min_filter_matrix[3][3] = {
    {9984, 9985, 9985},
    {9986, 9987, 9987},
    {9986, 9987, 9987}
};

static float float_from_bits(uint32_t bits)
{
    union {
        uint32_t u;
        float f;
    } value;
    value.u = bits;
    return value.f;
}

/* Reproduce the original VFP compare/condition-code sequence, not C's
 * unordered relational operators. VCMPE + VMRS followed by BLE takes the
 * first lower-bound branch for unordered operands (N != V); BPL on the
 * upper-bound compare also takes its branch for unordered operands (N == 0).
 * The lower-bound path then uses BLE/VMOVLE with the same unordered behavior.
 * Consequently, with a finite positive max, a NaN bias selects -max; a NaN
 * max is retained by the unordered max-vs-minus-max BLE. */
static float clamp_lod_bias_vfp(float bias, float max_bias)
{
    union {
        float f;
        uint32_t u;
    } bias_bits, max_bits, result_bits;

    bias_bits.f = bias;
    max_bits.f = max_bias;
    __asm__ volatile(
        "vmov s0, %[bias]\n\t"
        "vmov s1, %[max]\n\t"
        "vneg.f32 s2, s1\n\t"
        "vcmpe.f32 s0, s2\n\t"
        "vmrs APSR_nzcv, fpscr\n\t"
        "ble 1f\n\t"
        "vcmpe.f32 s0, s1\n\t"
        "vmrs APSR_nzcv, fpscr\n\t"
        "bpl 2f\n\t"
        "vmov.f32 s1, s0\n\t"
        "b 2f\n\t"
        "1:\n\t"
        "vcmpe.f32 s1, s2\n\t"
        "vmrs APSR_nzcv, fpscr\n\t"
        "ble 2f\n\t"
        "vcmpe.f32 s0, s2\n\t"
        "vmrs APSR_nzcv, fpscr\n\t"
        "vmovle.f32 s1, s2\n\t"
        "ble 2f\n\t"
        "vmov.f32 s1, s0\n\t"
        "2:\n\t"
        "vmov %[result], s1"
        : [result] "=r"(result_bits.u)
        : [bias] "r"(bias_bits.u), [max] "r"(max_bits.u)
        : "cc", "memory", "s0", "s1", "s2");
    return result_bits.f;
}

void settings(void)
{
    uint32_t stage = g_CurrActiveTexture; /* 0x180b54 */
    uint32_t wrap_u = g_TextureWrapModeU[stage];
    uint32_t wrap_v = g_TextureWrapModeV[stage];
    uint32_t mip_flag = 0u;
    TextureWords *texture = _pLastTexture[stage];

    if (texture != NULL) {
        const uint32_t flags = texture->flags;
        /* 0x180b80 `ubfx r9, r2, #5, #1` is unconditional: mip_flag comes from
         * bit 5 regardless of bit 2. Only the wrap override is gated by bit 2
         * (0x180b7c `tst r2, #4` + `movne`). */
        mip_flag = (flags >> 5) & UINT32_C(1);
        if ((flags & UINT32_C(4)) != 0u) {
            wrap_u = 1u;
            wrap_v = 1u;
        }
    }

    /* MAG_FILTER uses the distinct Mag table and the entry stage. */
    FuncPtr_glTexParameterf(
        TEX2D, MAG_FILTER,
        float_from_bits(g_TextureFilterMag[stage] == 1u
                            ? FLOAT_9729_BITS
                            : FLOAT_9728_BITS));

    if (mip_flag == 0u) {
        /* Original reload at 0x180bd4, after the MAG callback. */
        stage = g_CurrActiveTexture;
        FuncPtr_glTexParameterf(
            TEX2D, MIN_FILTER,
            float_from_bits(g_TextureFilterMin[stage] == 1u
                                ? FLOAT_9729_BITS
                                : FLOAT_9728_BITS));

        /* 0x180bf8/0x180c08: EQ selects s16 from 0x180e7c (33071). */
        FuncPtr_glTexParameterf(
            TEX2D, WRAP_S,
            float_from_bits(wrap_u == 1u ? FLOAT_33071_BITS
                                         : FLOAT_10497_BITS));
        FuncPtr_glTexParameterf(
            TEX2D, WRAP_T,
            float_from_bits(wrap_v == 1u ? FLOAT_33071_BITS
                                         : FLOAT_10497_BITS));
        return;
    }

    /* Original reload at 0x180c68, after MAG and at mip-filter entry. */
    stage = g_CurrActiveTexture;
    {
        const uint32_t mip = g_TextureFilterMip[stage];
        const uint32_t min = g_TextureFilterMin[stage];
        const int32_t min_filter = min_filter_matrix[mip][min];
        FuncPtr_glTexParameterf(TEX2D, MIN_FILTER, (float)min_filter);
    }

    if (g_SupportLODBiasExt != 0u) {
        /* Original reload at 0x180db8; this extension uses glTexEnvf. */
        stage = g_CurrActiveTexture;
        {
            const float bias = g_TextureMipBias[stage];
            const float clamped = clamp_lod_bias_vfp(bias, g_MaxLODBias);
            FuncPtr_glTexEnvf(TEXTURE_ENV, LOD_BIAS, clamped);
        }
    } else if (g_SupportLODBias != 0u) {
        /* Original reload at 0x180e50; preserve the raw float bit pattern. */
        stage = g_CurrActiveTexture;
        FuncPtr_glTexParameterf(TEX2D, LOD_BIAS,
                                g_TextureMipBias[stage]);
    }

    if (g_SupportAniso != 0u) {
        /* Original reload at 0x180d00. The comparison is signed int32. */
        stage = g_CurrActiveTexture;
        if (g_TextureFilterMip[stage] == 2u) {
            int32_t requested = (int32_t)g_TextureMaxAniso[stage];
            if (requested >= g_MaxAniso)
                requested = g_MaxAniso;
            FuncPtr_glTexParameterf(TEX2D, MAX_ANISO_EXT,
                                    (float)requested);
        } else {
            FuncPtr_glTexParameterf(TEX2D, MAX_ANISO_EXT, 1.0f);
        }
    }

    if (g_SupportMinMaxLOD != 0u) {
        /* Reload immediately before each callback: 0x180d6c / 0x180d8c. */
        stage = g_CurrActiveTexture;
        FuncPtr_glTexParameterf(TEX2D, LOD_MIN, g_TextureMinMip[stage]);

        stage = g_CurrActiveTexture;
        FuncPtr_glTexParameterf(TEX2D, LOD_MAX, g_TextureMaxMip[stage]);
    }

    /* Saved local values: the original EQ path selects pool s16=33071. */
    FuncPtr_glTexParameterf(
        TEX2D, WRAP_S,
        float_from_bits(wrap_u == 1u ? FLOAT_33071_BITS
                                     : FLOAT_10497_BITS));
    FuncPtr_glTexParameterf(
        TEX2D, WRAP_T,
        float_from_bits(wrap_v == 1u ? FLOAT_33071_BITS
                                     : FLOAT_10497_BITS));
}
