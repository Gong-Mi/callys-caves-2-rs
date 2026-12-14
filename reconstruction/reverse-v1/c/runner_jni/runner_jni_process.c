/*
 * Semantic C intermediate recovery of the frame-processing and GUI-dimension
 * RunnerJNILib native JNI entry points from libyoyo_armv7.so
 * (SHA-256: 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a).
 *
 * Functions (3, 1,348 B total):
 *   - Java_com_yoyogames_runner_RunnerJNILib_Process      (0x00294518, 1,244 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_getGuiWidth  (0x00292a14,    52 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_getGuiHeight (0x00292a48,    52 B)
 *
 * Status:
 *   tier:               bytecode_anchored
 *   translation:        semantic_c_intermediate
 *   semantics:          local_contract_recovered
 *   original_executed:  false
 *   phase_complete:     false
 *   equivalence_axis_4: not_measured
 *
 * External callees and globals are declared extern with no fake stubs.
 */

#include <stddef.h>
#include <stdint.h>

typedef void JNIEnv;
typedef void *jclass;
typedef void *jmethodID;
typedef int32_t jint;
typedef uint8_t jboolean;
typedef float jfloat;

/* GLenum constants used in Process() resume state reset. */
#define GL_LEQUAL       0x0203u
#define GL_LIGHTING     0x0b50u
#define GL_FOG          0x0b60u
#define GL_STENCIL_TEST 0x0b90u
#define GL_CULL_FACE    0x0b44u
#define GL_ALPHA_TEST   0x0bc0u
#define GL_DITHER       0x0bd0u
#define GL_BLEND        0x0be2u
#define GL_TEXTURE      0x1702u

/* Minimal Texture node prefix referenced during GLES1 resume invalidation. */
typedef struct Texture {
    uint8_t pad_00[0x14];
    int32_t field_14;  /* +0x14: set to -1 on GLES1 resume */
    uint8_t pad_18[0x1c];
    struct Texture *next; /* +0x34 */
} Texture;

/* Minimal hash-map node/bucket/map layout for g_surfaces (12 B in .bss). */
typedef struct SurfaceMapNode {
    uint8_t pad_00[0x04];
    struct SurfaceMapNode *next; /* +0x04 */
    uint8_t pad_08[0x04];
    void *data;                  /* +0x0c: released via operator delete */
} SurfaceMapNode;

typedef struct SurfaceMapBucket {
    SurfaceMapNode *head; /* +0x00 */
    SurfaceMapNode *tail; /* +0x04 */
} SurfaceMapBucket;

typedef struct SurfaceMap {
    SurfaceMapBucket *buckets; /* +0x00 */
    int32_t max_index;         /* +0x04: inclusive upper index */
    int32_t count;             /* +0x08 */
} SurfaceMap;

/* Resolved external callees. */
extern void setJNIEnv(JNIEnv *env);                                              /* @0x290614 */
extern JNIEnv *getJNIEnv(void);                                                  /* @0x290274 */
extern jint _ZN7_JNIEnv19CallStaticIntMethodEP7_jclassP10_jmethodIDz(
    JNIEnv *env, jclass clazz, jmethodID method, ...);                           /* @0x0f2878 */
extern void *memcpy(void *dst, const void *src, size_t n);                       /* @0x0b65bc (PLT) */
extern int64_t Timing_Time(void);                                                /* @0x215148 */
extern void _Z20GR_D3D_Settings_Initv(void);                                    /* @0x168a50 */
extern void _Z20GR_D3D_Lights_Resumev(void);                                    /* @0x17fb70 */
extern void _Z20ResetCurrentTexturesv(void);                                    /* @0x182d50 */
extern void _Z22InvalidateOGLResourcesv(void);                                  /* @0x17daa8 */
extern void _Z16InitOGLResourcesv(void);                                        /* @0x17da94 */
extern void _ZdlPv(void *ptr);                                                   /* @0x27d1d0 */
extern void _ZN13MemoryManager4FreeEPKv(const void *ptr);                        /* @0x27c2d0 */
extern void _Z16MainLoop_Processv(void);                                         /* @0x1d4778 */
extern void _Z13DoFrameTimingv(void);                                            /* @0x2903f8 */
extern void _Z11Run_EndGamev(void);                                              /* @0x1d1b38 */
extern void _Z9EndOfGamev(void);                                                 /* @0x2a16bc */
extern void _Z9Terminatev(void);                                                 /* @0x28fe4c */
extern void _Z4Quitv(void);                                                      /* @0x2a27fc */
extern void _Z7RunGamev(void);                                                   /* @0x2a2c3c */
extern void _Z19FINALIZE_Run_Globalv(void);                                      /* @0x1cba6c */

/* Resolved external globals. */
extern int32_t g_GUI_Width;                                                      /* @0x3f50d0 (.data, init=-1) */
extern int32_t g_GUI_Height;                                                     /* @0x3f50cc (.data, init=-1) */
extern int32_t g_DeviceWidth;                                                    /* @0x3f26c0 (.data, init=1024) */
extern int32_t g_DeviceHeight;                                                   /* @0x3f26bc (.data, init=768) */
extern int32_t g_ClientWidth;                                                    /* @0x3f50a8 (.data, init=640) */
extern int32_t g_ClientHeight;                                                   /* @0x3f50a4 (.data, init=480) */
extern float g_DisplayRefresh;                                                   /* @0x3f5120 (.data, init=60.0f) */
extern uint8_t g_AndroidResume;                                                  /* @0x7577bc (.bss) */
extern int32_t g_AndroidActivationNum;                                           /* @0x7577b8 (.bss) */
extern int32_t g_UsingGL2;                                                       /* @0x3f26dc (.data, init=1) */
extern void (*FuncPtr_glDepthRangef)(float near_val, float far_val);             /* @0x479c24 (.bss) */
extern void (*FuncPtr_glDisable)(uint32_t cap);                                  /* @0x479c80 (.bss) */
extern void (*FuncPtr_glDepthFunc)(uint32_t func);                               /* @0x479c20 (.bss) */
extern void (*FuncPtr_glViewport)(int32_t x, int32_t y, int32_t w, int32_t h);   /* @0x479c2c (.bss) */
extern void (*FuncPtr_glScissor)(int32_t x, int32_t y, int32_t w, int32_t h);    /* @0x479c18 (.bss) */
extern jclass g_jniClass;                                                        /* @0x756d44 (.bss) */
extern jmethodID g_methodHasVsyncHandler;                                        /* @0x756c08 (.bss) */
extern float g_AccelX;                                                           /* @0x484abc (.bss) */
extern float g_AccelY;                                                           /* @0x484ab8 (.bss) */
extern float g_AccelZ;                                                           /* @0x484ab4 (.bss) */
extern uint8_t g_FrameCounting;                                                  /* @0x756bf1 (.bss) */
extern uint8_t g_fKeypadOpen;                                                    /* @0x484aae (.bss) */
extern int32_t g_Orientation;                                                    /* @0x484ce0 (.bss) */
extern uint8_t g_localInputEvents[2560];                                         /* @0x756d48 (.bss, 2560 B) */
extern uint8_t g_InputEvents[2560];                                              /* @0x533c58 (.bss, 2560 B) */
extern int64_t g_lastProcessStartTime_756be0;                                    /* @0x756be0 (.bss, static PC-rel @0x2946fc) */
extern uint8_t g_ForceSleepTiming;                                               /* @0x5429e4 (.bss) */
extern uint8_t Run_Running;                                                      /* @0x54297a (.bss) */
extern int64_t g_totalRenderTime;                                                /* @0x4a2108 (.bss, 8 B) */
extern uint8_t g_ReStart;                                                        /* @0x479a31 (.data, init=1) */
extern uint8_t g_FirstRun;                                                       /* @0x479a30 (.data, init=1) */
extern Texture *_ZN7Texture9ms_pFirstE;                                          /* @0x4a2110 (.bss) */
extern SurfaceMap g_surfaces;                                                    /* @0x48ffb0 (.bss, 12 B) */

static void clear_surfaces_map(void)
{
    int32_t i = g_surfaces.max_index;
    for (; i >= 0; --i) {
        SurfaceMapBucket *bucket = &g_surfaces.buckets[i];
        SurfaceMapNode *node = bucket->head;
        bucket->head = NULL;
        bucket->tail = NULL;
        while (node != NULL) {
            SurfaceMapNode *next = node->next;
            _ZdlPv(node->data);
            _ZN13MemoryManager4FreeEPKv(node);
            g_surfaces.count -= 1;
            node = next;
        }
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_getGuiWidth
 * Entry: 0x00292a14, Size: 52 B
 */
jint Java_com_yoyogames_runner_RunnerJNILib_getGuiWidth(
    JNIEnv *env, jclass clazz)
{
    (void)clazz;
    /* @0x292a18 */
    setJNIEnv(env);
    /* @0x292a1c..0x292a2c: returns g_GUI_Width if >= 0 */
    int32_t gui_w = g_GUI_Width;
    if (gui_w >= 0) {
        return gui_w;
    }
    /* @0x292a30..0x292a3c: fallback to g_DeviceWidth */
    return g_DeviceWidth;
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_getGuiHeight
 * Entry: 0x00292a48, Size: 52 B
 */
jint Java_com_yoyogames_runner_RunnerJNILib_getGuiHeight(
    JNIEnv *env, jclass clazz)
{
    (void)clazz;
    /* @0x292a4c */
    setJNIEnv(env);
    /* @0x292a50..0x292a60: returns g_GUI_Height if >= 0 */
    int32_t gui_h = g_GUI_Height;
    if (gui_h >= 0) {
        return gui_h;
    }
    /* @0x292a64..0x292a70: fallback to g_DeviceHeight */
    return g_DeviceHeight;
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_Process
 * Entry: 0x00294518, Size: 1,244 B
 *
 * Original ABI (arm32 softfp):
 *   r0 = env, r1 = clazz, r2 = width, r3 = height,
 *   [sp+0] = accel_x, [sp+4] = accel_y, [sp+8] = accel_z,
 *   [sp+12] = keypad_open, [sp+16] = orientation, [sp+20] = refresh_rate.
 *
 * Preserved quirks:
 *   - g_DisplayRefresh is written from refresh_rate as a raw 32-bit word
 *     before setJNIEnv(env) is called (@0x29453c..0x29454c).
 *   - On resume with g_UsingGL2 == 0, g_UsingGL2 is re-read after clearing
 *     g_surfaces (@0x294888..0x294890), so a side-effect mutating it to 1
 *     would fall through into the g_UsingGL2 == 1 branch as well. The
 *     g_UsingGL2 == 1 branch does not re-check g_UsingGL2 (@0x294970).
 *   - clear_surfaces_map() is duplicated inline in both GLES1 and GLES2
 *     resume branches and passes node->data straight to operator delete.
 *   - When Run_Running == 0, teardown invokes _Z7RunGamev() before
 *     _Z19FINALIZE_Run_Globalv(), then re-reads Run_Running after
 *     Timing_Time() to pick the return code (1=running, 2=restart, 0=quit).
 */
jint Java_com_yoyogames_runner_RunnerJNILib_Process(
    JNIEnv *env,
    jclass clazz,
    jint width,
    jint height,
    jfloat accel_x,
    jfloat accel_y,
    jfloat accel_z,
    jboolean keypad_open,
    jint orientation,
    jfloat refresh_rate)
{
    (void)clazz;

    /* @0x294520..0x294550: store raw 32-bit refresh_rate word before setJNIEnv */
    g_DisplayRefresh = refresh_rate;
    setJNIEnv(env);

    /* @0x294554..0x294640: Android resume / GL context restore path */
    if (g_AndroidResume != 0) {
        /* @0x29456c..0x294588 */
        if (g_UsingGL2 == 0) {
            /* @0x2947ec..0x294810: invalidate all linked Texture entries */
            for (Texture *tex = _ZN7Texture9ms_pFirstE; tex != NULL; tex = tex->next) {
                tex->field_14 = -1;
            }
            /* @0x294814..0x294884 */
            clear_surfaces_map();
            /* @0x294888..0x294890: re-reads g_UsingGL2 before checking == 1 */
        }

        if (g_UsingGL2 == 1) {
            /* @0x2948f4..0x294970 */
            _Z22InvalidateOGLResourcesv();
            _Z16InitOGLResourcesv();
            clear_surfaces_map();
        }

        /* @0x29458c..0x2945e4: reset common GL state */
        FuncPtr_glDepthRangef(0.0f, 1.0f);
        FuncPtr_glDisable(GL_BLEND);
        FuncPtr_glDisable(GL_CULL_FACE);
        FuncPtr_glDisable(GL_STENCIL_TEST);
        FuncPtr_glDisable(GL_TEXTURE);
        FuncPtr_glDisable(GL_DITHER);

        /* @0x2945e8..0x2945f4, @0x2948c4..0x2948e8: GLES1-only disables */
        if (g_UsingGL2 == 0) {
            FuncPtr_glDisable(GL_ALPHA_TEST);
            FuncPtr_glDisable(GL_FOG);
            FuncPtr_glDisable(GL_LIGHTING);
        }

        /* @0x2945f8..0x294610 */
        FuncPtr_glDepthFunc(GL_LEQUAL);
        _Z20GR_D3D_Settings_Initv();
        _Z20GR_D3D_Lights_Resumev();

        /* @0x294614..0x294620, @0x2948ec..0x2948f0 */
        if (g_UsingGL2 == 1) {
            _Z20ResetCurrentTexturesv();
        }

        /* @0x294624..0x294640 */
        g_AndroidResume = 0;
        g_AndroidActivationNum += 1;
    }

    /* @0x294644..0x2946a0: query Java vsync handler and update g_FrameCounting */
    JNIEnv *jni = getJNIEnv();
    jint has_vsync = _ZN7_JNIEnv19CallStaticIntMethodEP7_jclassP10_jmethodIDz(
        jni, g_jniClass, g_methodHasVsyncHandler);
    g_FrameCounting = (uint8_t)(has_vsync == 1);

    /* @0x2946a4..0x2946d8: latch sensor/orientation inputs and copy event ring */
    g_AccelX = accel_x;
    g_AccelY = accel_y;
    g_AccelZ = accel_z;
    g_fKeypadOpen = (uint8_t)(keypad_open & 1u);
    g_Orientation = orientation;
    memcpy(g_InputEvents, g_localInputEvents, 2560u);

    /* @0x2946dc..0x294700: record frame start timestamp */
    int64_t t_start = Timing_Time();
    g_lastProcessStartTime_756be0 = t_start;

    /* @0x294700..0x294730: set full-surface viewport and scissor */
    FuncPtr_glViewport(0, 0, width, height);
    FuncPtr_glScissor(0, 0, width, height);

    /* @0x294734..0x294764: update client/device dimensions */
    g_ClientWidth = width;
    g_DeviceWidth = width;
    g_ClientHeight = height;
    g_DeviceHeight = height;

    /* @0x294768..0x294788, @0x2948bc..0x2948c0 */
    _Z16MainLoop_Processv();
    if (g_ForceSleepTiming == 0 && g_FrameCounting != 0) {
        _Z13DoFrameTimingv();
    }

    /* @0x29478c..0x29479c, @0x294894..0x2948b8 */
    if (Run_Running == 0) {
        _Z11Run_EndGamev();
        _Z9EndOfGamev();
        _Z9Terminatev();
        _Z4Quitv();
        _Z7RunGamev();
        _Z19FINALIZE_Run_Globalv();
        g_FirstRun = 0;
    }

    /* @0x2947a0..0x2947dc: record elapsed frame time and return run status */
    int64_t t_end = Timing_Time();
    g_totalRenderTime = t_end - t_start;

    if (Run_Running != 0) {
        return 1;
    }
    if (g_ReStart != 0) {
        return 2;
    }
    return 0;
}
