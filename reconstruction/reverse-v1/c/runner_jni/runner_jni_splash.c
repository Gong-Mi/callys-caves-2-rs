/*
 * Semantic C intermediate recovery of the splash-screen renderer
 * RunnerJNILib native JNI entry point from libyoyo_armv7.so
 * (SHA-256: 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a).
 *
 * Functions (1, 1,864 B total):
 *   - Java_com_yoyogames_runner_RunnerJNILib_RenderSplash (0x00291e40, 1,864 B)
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
#include <stdlib.h>
#include <string.h>

typedef void JNIEnv;
typedef void *jclass;
typedef int32_t jint;
typedef float jfloat;

/* GLenum constants used in RenderSplash(). */
#define GL_TRIANGLE_STRIP         0x0005u
#define GL_TEXTURE_2D             0x0de1u
#define GL_UNSIGNED_BYTE          0x1401u
#define GL_FLOAT                  0x1406u
#define GL_FIXED                  0x140cu
#define GL_MODELVIEW              0x1700u
#define GL_PROJECTION             0x1701u
#define GL_TEXTURE                0x1702u
#define GL_COLOR_BUFFER_BIT       0x4000u
#define GL_VERTEX_ARRAY           0x8074u
#define GL_COLOR_ARRAY            0x8076u
#define GL_TEXTURE_COORD_ARRAY    0x8078u
#define GL_FRAGMENT_SHADER        0x8b30u
#define GL_VERTEX_SHADER          0x8b31u
#define GL_LINK_STATUS            0x8b82u
#define GL_INFO_LOG_LENGTH        0x8b84u

/* 4x4 matrix storage for splash_projection (64 B in .data, identity init). */
typedef struct yyMatrix {
    float m[16];
} yyMatrix;

/* Minimal vtable prefix for dbg_csol (slot +0x0c is the variadic log method). */
typedef struct DbgConsoleVtable {
    void *slot_00;
    void *slot_04;
    void *slot_08;
    void (*output)(void *self, const char *fmt, ...); /* +0x0c */
} DbgConsoleVtable;

typedef struct DbgConsole {
    const DbgConsoleVtable *vtable;
} DbgConsole;

/* 20-byte interleaved vertex layout for the GLES1 fixed-point splash quad. */
typedef struct SplashGL1Vertex {
    int32_t  x;     /* +0x00: GL_FIXED 16.16 */
    int32_t  y;     /* +0x04: GL_FIXED 16.16 */
    int32_t  u;     /* +0x08: GL_FIXED 16.16 */
    int32_t  v;     /* +0x0c: GL_FIXED 16.16 */
    uint32_t color; /* +0x10: RGBA unsigned bytes (0xffffffff) */
} SplashGL1Vertex;

/* 16-byte interleaved vertex layout for the GLES2 float splash quad. */
typedef struct SplashGL2Vertex {
    float x; /* +0x00: NDC x */
    float y; /* +0x04: NDC y */
    float u; /* +0x08 */
    float v; /* +0x0c */
} SplashGL2Vertex;

/* Cached GLES2 splash shader state @0x756bd0 (16 B in .bss). */
typedef struct SplashShaderState {
    uint32_t vsh;         /* +0x00 */
    uint32_t fsh;         /* +0x04 */
    uint32_t program;     /* +0x08 */
    int32_t  link_status; /* +0x0c */
} SplashShaderState;

/* Cached GLES2 attribute/uniform locations @0x3f7798 (12 B in .data, init {-1,-1,-1}). */
typedef struct SplashShaderLocs {
    int32_t pos;     /* +0x00: "i_vPosition" */
    int32_t uv;      /* +0x04: "i_vTexcoord" */
    int32_t sampler; /* +0x08: "s_TexSampler" */
} SplashShaderLocs;

/* Resolved external callees. */
extern void _Z15ImportGLLibraryv(void);                                    /* @0x28fce4 */
extern void setJNIEnv(JNIEnv *env);                                        /* @0x290614 */
extern void _ZN8yyMatrix7OrthoLHEPS_ffff(
    yyMatrix *out, float w, float h, float znear, float zfar);             /* @0x27b274 */
extern uint32_t _Z10LoadShaderjPKcPPc(
    uint32_t type, const char *src, char **out_log);                       /* @0x1865bc */

/* Resolved external globals. */
extern int32_t g_UsingGL2;                                                 /* @0x3f26dc (.data, init=1) */
extern int32_t g_DeviceWidth;                                              /* @0x3f26c0 (.data, init=1024) */
extern int32_t g_DeviceHeight;                                             /* @0x3f26bc (.data, init=768) */
extern yyMatrix splash_projection;                                         /* @0x3f77b8 (.data, identity) */
extern DbgConsole *dbg_csol;                                               /* @0x3eb70c (.data.rel.ro) */

/* File-local (PC-relative, non-exported) statics referenced by RenderSplash. */
extern SplashShaderState g_splashShader_756bd0;                            /* @0x756bd0 (.bss, 16 B) */
extern SplashShaderLocs  g_splashLocs_3f7798;                              /* @0x3f7798 (.data, init={-1,-1,-1}) */

/* Resolved GL function pointers (.bss). */
extern void     (*FuncPtr_glClearColor)(float r, float g, float b, float a); /* @0x479bf4 */
extern void     (*FuncPtr_glClear)(uint32_t mask);                         /* @0x479c90 */
extern void     (*FuncPtr_glMatrixMode)(uint32_t mode);                    /* @0x479c54 */
extern void     (*FuncPtr_glLoadIdentity)(void);                           /* @0x479c60 */
extern void     (*FuncPtr_glMultMatrixf)(const float *m);                  /* @0x479b78 */
extern void     (*FuncPtr_glVertexPointer)(
    int32_t size, uint32_t type, int32_t stride, const void *ptr);         /* @0x479c30 */
extern void     (*FuncPtr_glEnableClientState)(uint32_t cap);              /* @0x479c70 */
extern void     (*FuncPtr_glTexCoordPointer)(
    int32_t size, uint32_t type, int32_t stride, const void *ptr);         /* @0x479b9c */
extern void     (*FuncPtr_glColorPointer)(
    int32_t size, uint32_t type, int32_t stride, const void *ptr);         /* @0x479c84 */
extern void     (*FuncPtr_glEnable)(uint32_t cap);                         /* @0x479c74 */
extern uint32_t (*FuncPtr_glCreateProgram)(void);                          /* @0x479b08 */
extern void     (*FuncPtr_glAttachShader)(uint32_t prog, uint32_t shader); /* @0x479b04 */
extern void     (*FuncPtr_glLinkProgram)(uint32_t prog);                   /* @0x479b00 */
extern void     (*FuncPtr_glGetProgramiv)(
    uint32_t prog, uint32_t pname, int32_t *params);                       /* @0x479afc */
extern int32_t  (*FuncPtr_glGetAttribLocation)(
    uint32_t prog, const char *name);                                      /* @0x479af4 */
extern int32_t  (*FuncPtr_glGetUniformLocation)(
    uint32_t prog, const char *name);                                      /* @0x479af0 */
extern void     (*FuncPtr_glUseProgram)(uint32_t prog);                    /* @0x479b30 */
extern uint32_t (*FuncPtr_glGetError)(void);                               /* @0x479c68 */
extern void     (*FuncPtr_glVertexAttribPointer)(
    uint32_t index, int32_t size, uint32_t type, uint8_t normalized,
    int32_t stride, const void *ptr);                                      /* @0x479b20 */
extern void     (*FuncPtr_glEnableVertexAttribArray)(uint32_t index);      /* @0x479b28 */
extern void     (*FuncPtr_glUniform1i)(int32_t loc, int32_t v0);           /* @0x479b2c */
extern void     (*FuncPtr_glDrawArrays)(
    uint32_t mode, int32_t first, int32_t count);                          /* @0x479c78 */
extern void     (*FuncPtr_glGetProgramInfoLog)(
    uint32_t prog, int32_t buf_size, int32_t *length, char *info_log);     /* @0x479af8 */
extern void     (*FuncPtr_glDeleteProgram)(uint32_t prog);                 /* @0x479b38 */

/* Verbatim .rodata vertex shader source @0x358d78 (254 B incl. NUL). */
static const char kSplashVertexShaderSrc[254] =
    "attribute vec2 i_vPosition;\t\t\t\t\t\t\t\t\n"
    "attribute vec2 i_vTexcoord;\t\t\t\t\t\t\t\t\n"
    "varying vec2 o_vTexcoord;\t\t\t\t\t\t\t\t\t\n"
    "void main()\t\t\t\t\t\t\t\t\t\t\t\t\n"
    "{\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n"
    "   gl_Position = vec4(i_vPosition, 0.0, 1.0);\t\t\t\t\n"
    "   o_vTexcoord = i_vTexcoord;\t\t\t\t\t\t\t\t\n"
    "}\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n";

/* Verbatim .rodata fragment shader source @0x358e78 (224 B incl. NUL). */
static const char kSplashFragmentShaderSrc[224] =
    "precision mediump float;\t\t\t\t\t\t\t\t\t\n"
    "varying vec2 o_vTexcoord;\t\t\t\t\t\t\t\t\t\n"
    "uniform sampler2D s_TexSampler;\t\t\t\t\t\t\t\n"
    "void main()\t\t\t\t\t\t\t\t\t\t\t\t\n"
    "{\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n"
    "\tgl_FragColor = texture2D( s_TexSampler, o_vTexcoord );\t\n"
    "}\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n";

/*
 * Java_com_yoyogames_runner_RunnerJNILib_RenderSplash
 * Entry: 0x00291e40, Size: 1,864 B (0x748)
 *
 * Original quirks preserved faithfully:
 *   1. Parameters r2 and r3 (the two splash-name/unused arguments) are ignored.
 *   2. Uses two sequential checks `if (g_UsingGL2 == 1) { ... }` followed by
 *      re-reading `g_UsingGL2` and checking `if (g_UsingGL2 == 0) { ... }`.
 *      Values other than 0 or 1 return immediately without drawing.
 *   3. GLES1 path clears to opaque yellow (1.0f, 1.0f, 0.0f, 1.0f).
 *   4. Neither path guards against tex_w == 0 or tex_h == 0 before dividing.
 *   5. GLES2 path copies both shader sources onto the stack on every call even
 *      when the cached program is already linked and valid.
 *   6. On link failure, glDeleteProgram() is called without clearing
 *      g_splashShader_756bd0.program (link_status remains 0 so the next call
 *      rebuilds). malloc(info_len) is not NULL-checked before
 *      glGetProgramInfoLog().
 *   7. If glGetError() != 0 after glUseProgram(), g_splashShader_756bd0.program
 *      is zeroed, but execution falls through and still draws the quad.
 *   8. GLES2 path does not call glClearColor()/glClear().
 */
void Java_com_yoyogames_runner_RunnerJNILib_RenderSplash(
    JNIEnv *env,
    jclass clazz,
    jint unused_arg2,
    jint unused_arg3,
    jint screen_w,   /* [sp + 0x268] */
    jint screen_h,   /* [sp + 0x26c] */
    jint tex_w,      /* [sp + 0x270] */
    jint tex_h,      /* [sp + 0x274] */
    jint src_w,      /* [sp + 0x278] */
    jint src_h)      /* [sp + 0x27c] */
{
    (void)clazz;
    (void)unused_arg2;
    (void)unused_arg3;

    /* @0x291e40..0x291e64: prologue, stack canary (__stack_chk_guard -> [sp+0x23c]) */
    /* @0x291e68..0x291e70 */
    _Z15ImportGLLibraryv();
    setJNIEnv(env);

    /* @0x291e74..0x291e84: if (g_UsingGL2 == 1) -> @0x29212c */
    if (g_UsingGL2 == 1) {
        char vsh_buf[254]; /* @sp+0x13c */
        char fsh_buf[224]; /* @sp+0x05c */

        /* @0x29212c..0x292158: copy shader sources onto stack unconditionally */
        memcpy(vsh_buf, kSplashVertexShaderSrc, sizeof(vsh_buf));
        memcpy(fsh_buf, kSplashFragmentShaderSrc, sizeof(fsh_buf));

        /* @0x29215c..0x292198: rebuild shader program if any field is 0 */
        if (g_splashShader_756bd0.vsh == 0 ||
            g_splashShader_756bd0.fsh == 0 ||
            g_splashShader_756bd0.program == 0 ||
            g_splashShader_756bd0.link_status == 0) {
            /* @0x29224c..0x29227c */
            g_splashShader_756bd0.vsh =
                _Z10LoadShaderjPKcPPc(GL_VERTEX_SHADER, vsh_buf, NULL);
            g_splashShader_756bd0.fsh =
                _Z10LoadShaderjPKcPPc(GL_FRAGMENT_SHADER, fsh_buf, NULL);

            /* @0x292278..0x292294 */
            g_splashShader_756bd0.program = FuncPtr_glCreateProgram();
            if (g_splashShader_756bd0.program == 0) {
                /* @0x292294 -> @0x291e90 epilogue */
                return;
            }

            /* @0x292298..0x2922e8 */
            FuncPtr_glAttachShader(
                g_splashShader_756bd0.program, g_splashShader_756bd0.vsh);
            FuncPtr_glAttachShader(
                g_splashShader_756bd0.program, g_splashShader_756bd0.fsh);
            FuncPtr_glLinkProgram(g_splashShader_756bd0.program);
            FuncPtr_glGetProgramiv(
                g_splashShader_756bd0.program,
                GL_LINK_STATUS,
                &g_splashShader_756bd0.link_status);

            /* @0x2922ec..0x2922f4 */
            if (g_splashShader_756bd0.link_status == 0) {
                /* @0x2924ec..0x292580 */
                int32_t info_len = 0; /* @sp+0x0c */
                FuncPtr_glGetProgramiv(
                    g_splashShader_756bd0.program,
                    GL_INFO_LOG_LENGTH,
                    &info_len);
                if (info_len > 1) {
                    char *info_log = (char *)malloc((size_t)info_len);
                    FuncPtr_glGetProgramInfoLog(
                        g_splashShader_756bd0.program,
                        info_len,
                        NULL,
                        info_log);
                    dbg_csol->vtable->output(
                        dbg_csol,
                        "Error linking program:\n%s\n", /* @0x34bf94 */
                        info_log);
                    free(info_log);
                }
                FuncPtr_glDeleteProgram(g_splashShader_756bd0.program);
                return;
            }

            /* @0x2922f8..0x292358 */
            g_splashLocs_3f7798.pos = FuncPtr_glGetAttribLocation(
                g_splashShader_756bd0.program, "i_vPosition");   /* @0x358d50 */
            g_splashLocs_3f7798.uv = FuncPtr_glGetAttribLocation(
                g_splashShader_756bd0.program, "i_vTexcoord");   /* @0x358d5c */
            g_splashLocs_3f7798.sampler = FuncPtr_glGetUniformLocation(
                g_splashShader_756bd0.program, "s_TexSampler");  /* @0x358d68 */
        }

        /* @0x29235c..0x29236c */
        FuncPtr_glUseProgram(g_splashShader_756bd0.program);

        /* @0x292370..0x292390: clear cached program handle on GL error, fall through */
        if (FuncPtr_glGetError() != 0) {
            g_splashShader_756bd0.program = 0;
        }

        /* @0x29239c..0x2923f4 */
        g_DeviceWidth = screen_w;
        g_DeviceHeight = screen_h;

        /* @0x292394..0x292454: build 4-vertex NDC quad on stack (@sp+0x0c, stride 16) */
        const float u_max = (float)src_w * (1.0f / (float)tex_w);
        const float v_max = (float)src_h * (1.0f / (float)tex_h);
        const SplashGL2Vertex verts[4] = {
            { -1.0f,  1.0f, 0.0f,  0.0f  },
            {  1.0f,  1.0f, u_max, 0.0f  },
            { -1.0f, -1.0f, 0.0f,  v_max },
            {  1.0f, -1.0f, u_max, v_max },
        };

        /* @0x292458..0x2924e0 */
        FuncPtr_glVertexAttribPointer(
            (uint32_t)g_splashLocs_3f7798.pos,
            2,
            GL_FLOAT,
            0,
            (int32_t)sizeof(SplashGL2Vertex),
            &verts[0].x);
        FuncPtr_glVertexAttribPointer(
            (uint32_t)g_splashLocs_3f7798.uv,
            2,
            GL_FLOAT,
            0,
            (int32_t)sizeof(SplashGL2Vertex),
            &verts[0].u);
        FuncPtr_glEnableVertexAttribArray((uint32_t)g_splashLocs_3f7798.pos);
        FuncPtr_glEnableVertexAttribArray((uint32_t)g_splashLocs_3f7798.uv);
        FuncPtr_glUniform1i(g_splashLocs_3f7798.sampler, 0);
        FuncPtr_glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        /* @0x2924e4..0x2924e8: re-reads g_UsingGL2 and branches to @0x291e88 */
    }

    /* @0x291e88..0x291e8c: if (g_UsingGL2 == 0) -> @0x291eac */
    if (g_UsingGL2 == 0) {
        /* @0x291eac..0x291ee8 */
        g_DeviceWidth = screen_w;
        g_DeviceHeight = screen_h;
        FuncPtr_glClearColor(1.0f, 1.0f, 0.0f, 1.0f);

        /* @0x291eec..0x291efc */
        FuncPtr_glClear(GL_COLOR_BUFFER_BIT);

        /* @0x291f00..0x291f38 */
        const float half_w = (float)screen_w * 0.5f;
        const float half_h = (float)screen_h * 0.5f;
        _ZN8yyMatrix7OrthoLHEPS_ffff(
            &splash_projection,
            (float)screen_w,
            (float)(-screen_h),
            1.0f,
            32000.0f); /* 0x46fa0000 */

        /* @0x291f3c..0x291f88 */
        FuncPtr_glMatrixMode(GL_PROJECTION);
        FuncPtr_glLoadIdentity();
        FuncPtr_glMultMatrixf(splash_projection.m);
        FuncPtr_glMatrixMode(GL_MODELVIEW);
        FuncPtr_glLoadIdentity();

        /* @0x291f8c..0x292068: build 4-vertex GL_FIXED (16.16) quad (@sp+0x0c, stride 20) */
        const float fixed_scale = 65536.0f; /* @0x29219c = 0x47800000 */
        const int32_t x_min = (int32_t)(-(half_w * fixed_scale));
        const int32_t y_min = (int32_t)(-(half_h * fixed_scale));
        const int32_t x_max = (int32_t)(half_w * fixed_scale);
        const int32_t y_max = (int32_t)(half_h * fixed_scale);
        const int32_t u_max = (int32_t)(((float)src_w * (1.0f / (float)tex_w)) * fixed_scale);
        const int32_t v_max = (int32_t)(((float)src_h * (1.0f / (float)tex_h)) * fixed_scale);
        const SplashGL1Vertex verts[4] = {
            { x_min, y_min, 0,     0,     0xffffffffu },
            { x_max, y_min, u_max, 0,     0xffffffffu },
            { x_min, y_max, 0,     v_max, 0xffffffffu },
            { x_max, y_max, u_max, v_max, 0xffffffffu },
        };

        /* @0x29206c..0x292124 */
        FuncPtr_glVertexPointer(
            2, GL_FIXED, (int32_t)sizeof(SplashGL1Vertex), &verts[0].x);
        FuncPtr_glEnableClientState(GL_VERTEX_ARRAY);
        FuncPtr_glTexCoordPointer(
            2, GL_FIXED, (int32_t)sizeof(SplashGL1Vertex), &verts[0].u);
        FuncPtr_glEnableClientState(GL_TEXTURE_COORD_ARRAY);
        FuncPtr_glColorPointer(
            4, GL_UNSIGNED_BYTE, (int32_t)sizeof(SplashGL1Vertex), &verts[0].color);
        FuncPtr_glEnableClientState(GL_COLOR_ARRAY);
        FuncPtr_glMatrixMode(GL_TEXTURE);
        FuncPtr_glLoadIdentity();
        FuncPtr_glEnable(GL_TEXTURE_2D);
        FuncPtr_glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        /* @0x292128 -> @0x291e90 epilogue */
    }

    /* @0x291e90..0x291ea8 / @0x292584: stack canary verify + epilogue */
}
