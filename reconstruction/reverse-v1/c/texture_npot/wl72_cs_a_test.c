#include "current_settings.h"

#define MAX_CALLS 16u
#define CALL_PARAMETER 1u
#define CALL_ENV 2u

#define CHECK_AT(id, expression)                                      \
    do {                                                              \
        if (!(expression) && wl72_cs_a_first_failure == 0u)           \
            wl72_cs_a_first_failure = (uint32_t)(id);                 \
    } while (0)

TextureWords *volatile _pLastTexture[8];
uint32_t g_TextureFilterMag[8];
uint32_t g_TextureFilterMin[8];
uint32_t g_TextureFilterMip[8];
uint32_t g_TextureWrapModeU[8];
uint32_t g_TextureWrapModeV[8];
uint32_t g_TextureMaxAniso[8];
float g_TextureMinMip[8];
float g_TextureMaxMip[8];
float g_TextureMipBias[8];
uint8_t g_SupportAniso;
uint8_t g_SupportLODBiasExt;
uint8_t g_SupportLODBias;
uint8_t g_SupportMinMaxLOD;
int32_t g_MaxAniso;
float g_MaxLODBias;
volatile uint32_t g_CurrActiveTexture;
GlTexParameterf FuncPtr_glTexParameterf;
GlTexEnvf FuncPtr_glTexEnvf;

static TextureWords wl72_cs_a_textures[8];
static uint32_t wl72_cs_a_first_failure;
static uint32_t wl72_cs_a_call_count;
static uint32_t wl72_cs_a_rewrite_enabled;
static uint32_t wl72_cs_a_rewrite_count;
static uint32_t wl72_cs_a_stage_after[MAX_CALLS];

struct wl72_cs_a_call {
    uint32_t kind;
    uint32_t target;
    uint32_t pname;
    uint32_t value_bits;
};

static struct wl72_cs_a_call wl72_cs_a_calls[MAX_CALLS];

static uint32_t wl72_cs_a_bits(float value)
{
    union {
        float f;
        uint32_t u;
    } bits;
    bits.f = value;
    return bits.u;
}

static float wl72_cs_a_float(uint32_t bits)
{
    union {
        float f;
        uint32_t u;
    } value;
    value.u = bits;
    return value.f;
}

static void wl72_cs_a_record(uint32_t kind, uint32_t target, uint32_t pname,
                             float value)
{
    const uint32_t index = wl72_cs_a_call_count;
    if (index >= MAX_CALLS) {
        CHECK_AT(900u, 0);
        return;
    }
    wl72_cs_a_calls[index].kind = kind;
    wl72_cs_a_calls[index].target = target;
    wl72_cs_a_calls[index].pname = pname;
    wl72_cs_a_calls[index].value_bits = wl72_cs_a_bits(value);
    wl72_cs_a_call_count = index + 1u;
    if (wl72_cs_a_rewrite_enabled != 0u &&
        index < wl72_cs_a_rewrite_count)
        g_CurrActiveTexture = wl72_cs_a_stage_after[index];
}

static void wl72_cs_a_parameter(uint32_t target, uint32_t pname, float value)
{
    wl72_cs_a_record(CALL_PARAMETER, target, pname, value);
}

static void wl72_cs_a_env(uint32_t target, uint32_t pname, float value)
{
    wl72_cs_a_record(CALL_ENV, target, pname, value);
}

static void wl72_cs_a_reset(void)
{
    uint32_t i;
    g_CurrActiveTexture = 0u;
    g_SupportAniso = 0u;
    g_SupportLODBiasExt = 0u;
    g_SupportLODBias = 0u;
    g_SupportMinMaxLOD = 0u;
    g_MaxAniso = 0;
    g_MaxLODBias = 0.0f;
    wl72_cs_a_call_count = 0u;
    wl72_cs_a_rewrite_enabled = 0u;
    wl72_cs_a_rewrite_count = 0u;
    FuncPtr_glTexParameterf = wl72_cs_a_parameter;
    FuncPtr_glTexEnvf = wl72_cs_a_env;
    for (i = 0u; i < 8u; ++i) {
        _pLastTexture[i] = 0;
        g_TextureFilterMag[i] = 0u;
        g_TextureFilterMin[i] = 0u;
        g_TextureFilterMip[i] = 0u;
        g_TextureWrapModeU[i] = 0u;
        g_TextureWrapModeV[i] = 0u;
        g_TextureMaxAniso[i] = 0u;
        g_TextureMinMip[i] = 0.0f;
        g_TextureMaxMip[i] = 0.0f;
        g_TextureMipBias[i] = 0.0f;
        wl72_cs_a_textures[i].flags = 0u;
    }
    for (i = 0u; i < MAX_CALLS; ++i) {
        wl72_cs_a_calls[i].kind = 0u;
        wl72_cs_a_calls[i].target = 0u;
        wl72_cs_a_calls[i].pname = 0u;
        wl72_cs_a_calls[i].value_bits = 0u;
        wl72_cs_a_stage_after[i] = 0u;
    }
}

static void wl72_cs_a_expect_count(uint32_t count, uint32_t id)
{
    CHECK_AT(id, wl72_cs_a_call_count == count);
}

static void wl72_cs_a_expect_call(uint32_t index, uint32_t kind,
                                  uint32_t target, uint32_t pname,
                                  uint32_t value_bits, uint32_t id)
{
    CHECK_AT(id, index < wl72_cs_a_call_count);
    if (index < wl72_cs_a_call_count) {
        CHECK_AT(id + 1u, wl72_cs_a_calls[index].kind == kind);
        CHECK_AT(id + 2u, wl72_cs_a_calls[index].target == target);
        CHECK_AT(id + 3u, wl72_cs_a_calls[index].pname == pname);
        CHECK_AT(id + 4u, wl72_cs_a_calls[index].value_bits == value_bits);
    }
}

static void wl72_cs_a_rewrite_stages(uint32_t count, const uint32_t *stages)
{
    uint32_t i;
    wl72_cs_a_rewrite_enabled = 1u;
    wl72_cs_a_rewrite_count = count;
    for (i = 0u; i < count; ++i)
        wl72_cs_a_stage_after[i] = stages[i];
}

static void wl72_cs_a_test_no_mip_stage_and_saved_wrap(void)
{
    static const uint32_t after[] = {1u, 2u, 3u, 4u};
    wl72_cs_a_reset();
    g_CurrActiveTexture = 0u;
    g_TextureFilterMag[0] = 1u;
    g_TextureFilterMip[0] = 2u; /* Deliberate wrong-table discriminator. */
    g_TextureFilterMin[0] = 1u;
    g_TextureFilterMin[1] = 0u;
    g_TextureWrapModeU[0] = 1u;
    g_TextureWrapModeV[0] = 0u;
    g_TextureWrapModeU[1] = 0u;
    g_TextureWrapModeV[1] = 1u;
    wl72_cs_a_rewrite_stages(4u, after);

    settings();

    wl72_cs_a_expect_count(4u, 101u);
    wl72_cs_a_expect_call(0u, CALL_PARAMETER, 0x0de1u, 0x2800u,
                          0x46180400u, 102u);
    wl72_cs_a_expect_call(1u, CALL_PARAMETER, 0x0de1u, 0x2801u,
                          0x46180000u, 110u);
    wl72_cs_a_expect_call(2u, CALL_PARAMETER, 0x0de1u, 0x2802u,
                          0x47012f00u, 118u);
    wl72_cs_a_expect_call(3u, CALL_PARAMETER, 0x0de1u, 0x2803u,
                          0x46240400u, 126u);
}

static void wl72_cs_a_test_flag_wrap_override_without_mip(void)
{
    static const uint32_t after[] = {1u, 2u, 3u, 4u};
    wl72_cs_a_reset();
    g_CurrActiveTexture = 0u;
    wl72_cs_a_textures[0].flags = 4u;
    _pLastTexture[0] = &wl72_cs_a_textures[0];
    g_TextureFilterMag[0] = 0u;
    g_TextureFilterMin[1] = 1u;
    g_TextureWrapModeU[0] = 0u;
    g_TextureWrapModeV[0] = 0u;
    wl72_cs_a_rewrite_stages(4u, after);

    settings();

    wl72_cs_a_expect_count(4u, 140u);
    wl72_cs_a_expect_call(0u, CALL_PARAMETER, 0x0de1u, 0x2800u,
                          0x46180000u, 141u);
    wl72_cs_a_expect_call(1u, CALL_PARAMETER, 0x0de1u, 0x2801u,
                          0x46180400u, 149u);
    wl72_cs_a_expect_call(2u, CALL_PARAMETER, 0x0de1u, 0x2802u,
                          0x47012f00u, 157u);
    wl72_cs_a_expect_call(3u, CALL_PARAMETER, 0x0de1u, 0x2803u,
                          0x47012f00u, 165u);
}

static void wl72_cs_a_test_all_matrix_entries(void)
{
    static const int32_t matrix[3][3] = {
        {9984, 9985, 9985},
        {9986, 9987, 9987},
        {9986, 9987, 9987}
    };
    uint32_t mip;
    uint32_t min;
    uint32_t case_index = 0u;
    for (mip = 0u; mip < 3u; ++mip) {
        for (min = 0u; min < 3u; ++min) {
            const uint32_t after[] = {1u, 2u, 3u, 4u};
            const uint32_t base = 200u + case_index * 30u;
            wl72_cs_a_reset();
            g_CurrActiveTexture = 0u;
            wl72_cs_a_textures[0].flags = 0x24u;
            _pLastTexture[0] = &wl72_cs_a_textures[0];
            g_TextureFilterMag[0] = 1u;
            g_TextureFilterMag[1] = 0u;
            g_TextureFilterMip[0] = (mip + 1u) % 3u;
            g_TextureFilterMin[0] = (min + 1u) % 3u;
            g_TextureFilterMip[1] = mip;
            g_TextureFilterMin[1] = min;
            wl72_cs_a_rewrite_stages(4u, after);

            settings();

            wl72_cs_a_expect_count(4u, base);
            wl72_cs_a_expect_call(0u, CALL_PARAMETER, 0x0de1u, 0x2800u,
                                  0x46180400u, base + 1u);
            wl72_cs_a_expect_call(1u, CALL_PARAMETER, 0x0de1u, 0x2801u,
                                  wl72_cs_a_bits((float)matrix[mip][min]),
                                  base + 9u);
            wl72_cs_a_expect_call(2u, CALL_PARAMETER, 0x0de1u, 0x2802u,
                                  0x47012f00u, base + 17u);
            wl72_cs_a_expect_call(3u, CALL_PARAMETER, 0x0de1u, 0x2803u,
                                  0x47012f00u, base + 25u);
            ++case_index;
        }
    }
}

static void wl72_cs_a_test_full_callback_rereads(void)
{
    static const uint32_t after[] = {1u, 2u, 3u, 4u, 5u, 6u, 7u, 0u};
    wl72_cs_a_reset();
    g_CurrActiveTexture = 0u;
    wl72_cs_a_textures[0].flags = 0x24u;
    _pLastTexture[0] = &wl72_cs_a_textures[0];
    g_TextureFilterMag[0] = 1u;
    g_TextureFilterMip[0] = 0u;
    g_TextureFilterMin[0] = 0u;
    g_TextureFilterMip[1] = 1u;
    g_TextureFilterMin[1] = 2u;
    g_TextureMipBias[1] = 0.25f;
    g_TextureMipBias[2] = 3.5f;
    g_MaxLODBias = 2.0f;
    g_SupportLODBiasExt = 1u;
    g_SupportLODBias = 1u; /* Ext path must win. */
    g_SupportAniso = 1u;
    g_TextureFilterMip[3] = 2u;
    g_TextureMaxAniso[3] = UINT32_C(0xfffffff9); /* signed -7 */
    g_MaxAniso = 5;
    g_SupportMinMaxLOD = 1u;
    g_TextureMinMip[4] = -1.25f;
    g_TextureMinMip[5] = 99.0f;
    g_TextureMaxMip[4] = 88.0f;
    g_TextureMaxMip[5] = 9.5f;
    wl72_cs_a_rewrite_stages(8u, after);

    settings();

    wl72_cs_a_expect_count(8u, 301u);
    wl72_cs_a_expect_call(0u, CALL_PARAMETER, 0x0de1u, 0x2800u,
                          0x46180400u, 302u);
    wl72_cs_a_expect_call(1u, CALL_PARAMETER, 0x0de1u, 0x2801u,
                          wl72_cs_a_bits(9987.0f), 310u);
    wl72_cs_a_expect_call(2u, CALL_ENV, 0x8500u, 0x8501u,
                          wl72_cs_a_bits(2.0f), 318u);
    wl72_cs_a_expect_call(3u, CALL_PARAMETER, 0x0de1u, 0x84feu,
                          0xc0e00000u, 326u); /* float(-7) */
    wl72_cs_a_expect_call(4u, CALL_PARAMETER, 0x0de1u, 0x813au,
                          wl72_cs_a_bits(-1.25f), 334u);
    wl72_cs_a_expect_call(5u, CALL_PARAMETER, 0x0de1u, 0x813bu,
                          wl72_cs_a_bits(9.5f), 342u);
    wl72_cs_a_expect_call(6u, CALL_PARAMETER, 0x0de1u, 0x2802u,
                          0x47012f00u, 350u);
    wl72_cs_a_expect_call(7u, CALL_PARAMETER, 0x0de1u, 0x2803u,
                          0x47012f00u, 358u);
}

static void wl72_cs_a_test_raw_lod_bias_dispatch(void)
{
    static const uint32_t after[] = {1u, 2u, 3u, 4u, 5u};
    wl72_cs_a_reset();
    g_CurrActiveTexture = 0u;
    wl72_cs_a_textures[0].flags = 0x24u;
    _pLastTexture[0] = &wl72_cs_a_textures[0];
    g_TextureFilterMip[1] = 0u;
    g_TextureFilterMin[1] = 0u;
    g_TextureMipBias[1] = 0.25f;
    g_TextureMipBias[2] = wl72_cs_a_float(0x7fc12345u);
    g_SupportLODBiasExt = 0u;
    g_SupportLODBias = 1u;
    wl72_cs_a_rewrite_stages(5u, after);

    settings();

    wl72_cs_a_expect_count(5u, 401u);
    wl72_cs_a_expect_call(0u, CALL_PARAMETER, 0x0de1u, 0x2800u,
                          0x46180000u, 402u);
    wl72_cs_a_expect_call(1u, CALL_PARAMETER, 0x0de1u, 0x2801u,
                          wl72_cs_a_bits(9984.0f), 410u);
    wl72_cs_a_expect_call(2u, CALL_PARAMETER, 0x0de1u, 0x8501u,
                          0x7fc12345u, 418u);
    wl72_cs_a_expect_call(3u, CALL_PARAMETER, 0x0de1u, 0x2802u,
                          0x47012f00u, 426u);
    wl72_cs_a_expect_call(4u, CALL_PARAMETER, 0x0de1u, 0x2803u,
                          0x47012f00u, 434u);
}

struct wl72_cs_a_bias_case {
    uint32_t max_bits;
    uint32_t bias_bits;
    uint32_t result_bits;
};

static void wl72_cs_a_test_vfp_bias_cases(void)
{
    static const struct wl72_cs_a_bias_case cases[] = {
        {0x3fa00000u, 0x40400000u, 0x3fa00000u}, /* upper clamp */
        {0x3fa00000u, 0xc0000000u, 0xbfa00000u}, /* lower clamp */
        {0x3fa00000u, 0x3f000000u, 0x3f000000u}, /* in range */
        {0x3fa00000u, 0x7fc12345u, 0xbfa00000u}, /* unordered -> -max */
        {0x3fa00000u, 0x7f800000u, 0x3fa00000u}, /* +infinity */
        {0x3fa00000u, 0xff800000u, 0xbfa00000u}, /* -infinity */
        {0x7fc12345u, 0x3f000000u, 0x7fc12345u}, /* unordered max retained */
        {0x00000000u, 0x7fc12345u, 0x00000000u}, /* signed-zero compare */
        {0xbfa00000u, 0x00000000u, 0xbfa00000u}  /* negative max path */
    };
    uint32_t i;
    for (i = 0u; i < (uint32_t)(sizeof(cases) / sizeof(cases[0])); ++i) {
        static const uint32_t after[] = {1u, 2u, 3u, 4u, 5u};
        const uint32_t base = 500u + i * 20u;
        wl72_cs_a_reset();
        g_CurrActiveTexture = 0u;
        wl72_cs_a_textures[0].flags = 0x24u;
        _pLastTexture[0] = &wl72_cs_a_textures[0];
        g_TextureFilterMag[0] = 0u;
        g_TextureFilterMip[1] = 0u;
        g_TextureFilterMin[1] = 0u;
        g_MaxLODBias = wl72_cs_a_float(cases[i].max_bits);
        g_TextureMipBias[2] = wl72_cs_a_float(cases[i].bias_bits);
        g_SupportLODBiasExt = 1u;
        wl72_cs_a_rewrite_stages(5u, after);

        settings();

        wl72_cs_a_expect_count(5u, base);
        wl72_cs_a_expect_call(0u, CALL_PARAMETER, 0x0de1u, 0x2800u,
                              0x46180000u, base + 1u);
        wl72_cs_a_expect_call(1u, CALL_PARAMETER, 0x0de1u, 0x2801u,
                              wl72_cs_a_bits(9984.0f), base + 9u);
        wl72_cs_a_expect_call(2u, CALL_ENV, 0x8500u, 0x8501u,
                              cases[i].result_bits, base + 17u);
    }
}

static void wl72_cs_a_test_aniso_fallback(void)
{
    static const uint32_t after[] = {1u, 2u, 3u, 4u, 5u};
    wl72_cs_a_reset();
    g_CurrActiveTexture = 0u;
    wl72_cs_a_textures[0].flags = 0x24u;
    _pLastTexture[0] = &wl72_cs_a_textures[0];
    g_TextureFilterMip[1] = 2u;
    g_TextureFilterMin[1] = 0u;
    g_TextureFilterMip[3] = 1u; /* d00 reload selects fallback path. */
    g_TextureMaxAniso[1] = 99u;
    g_TextureMaxAniso[3] = (uint32_t)(int32_t)-99;
    g_MaxAniso = 7;
    g_SupportAniso = 1u;
    wl72_cs_a_rewrite_stages(5u, after);

    settings();

    wl72_cs_a_expect_count(5u, 710u);
    wl72_cs_a_expect_call(0u, CALL_PARAMETER, 0x0de1u, 0x2800u,
                          0x46180000u, 711u);
    wl72_cs_a_expect_call(1u, CALL_PARAMETER, 0x0de1u, 0x2801u,
                          wl72_cs_a_bits(9986.0f), 719u);
    wl72_cs_a_expect_call(2u, CALL_PARAMETER, 0x0de1u, 0x84feu,
                          0x3f800000u, 727u);
    wl72_cs_a_expect_call(3u, CALL_PARAMETER, 0x0de1u, 0x2802u,
                          0x47012f00u, 735u);
    wl72_cs_a_expect_call(4u, CALL_PARAMETER, 0x0de1u, 0x2803u,
                          0x47012f00u, 743u);
}

static void wl72_cs_a_test_bit5_without_bit2_enters_mip(void)
{
    static const uint32_t after[] = {1u, 2u, 3u, 4u};
    wl72_cs_a_reset();
    g_CurrActiveTexture = 0u;
    wl72_cs_a_textures[0].flags = 0x20u; /* bit 5 only: mip without wrap override */
    _pLastTexture[0] = &wl72_cs_a_textures[0];
    g_TextureFilterMag[0] = 0u;
    g_TextureFilterMip[1] = 1u;
    g_TextureFilterMin[1] = 0u;
    g_TextureWrapModeU[0] = 0u;
    g_TextureWrapModeV[0] = 1u;
    wl72_cs_a_rewrite_stages(4u, after);

    settings();

    wl72_cs_a_expect_count(4u, 801u);
    wl72_cs_a_expect_call(0u, CALL_PARAMETER, 0x0de1u, 0x2800u,
                          0x46180000u, 802u);
    wl72_cs_a_expect_call(1u, CALL_PARAMETER, 0x0de1u, 0x2801u,
                          wl72_cs_a_bits(9986.0f), 810u);
    wl72_cs_a_expect_call(2u, CALL_PARAMETER, 0x0de1u, 0x2802u,
                          0x46240400u, 818u);
    wl72_cs_a_expect_call(3u, CALL_PARAMETER, 0x0de1u, 0x2803u,
                          0x47012f00u, 826u);
}

int wl72_cs_a_test_main(void)
{
    wl72_cs_a_test_no_mip_stage_and_saved_wrap();
    wl72_cs_a_test_flag_wrap_override_without_mip();
    wl72_cs_a_test_all_matrix_entries();
    wl72_cs_a_test_full_callback_rereads();
    wl72_cs_a_test_raw_lod_bias_dispatch();
    wl72_cs_a_test_vfp_bias_cases();
    wl72_cs_a_test_aniso_fallback();
    wl72_cs_a_test_bit5_without_bit2_enters_mip();
    return (int)wl72_cs_a_first_failure;
}

int _start(void)
{
    return wl72_cs_a_test_main();
}
