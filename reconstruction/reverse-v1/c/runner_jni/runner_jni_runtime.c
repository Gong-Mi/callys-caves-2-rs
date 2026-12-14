/*
 * Semantic C intermediate recovery of the first minimal runtime batch of
 * RunnerJNILib native JNI entry points from libyoyo_armv7.so
 * (SHA-256: 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a).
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

#include <stdint.h>

typedef void JNIEnv;
typedef void *jclass;
typedef int32_t jint;
typedef uint8_t jboolean;
typedef float jfloat;

/* 20-byte element layout of g_localInputEvents (2560 B = 128 * 20 B in .bss). */
typedef struct LocalInputEvent {
    int32_t type;      /* +0x00: 0 (up), 0x80000002 (move), 0x80000003 (down) */
    int32_t x;         /* +0x04 */
    int32_t y;         /* +0x08 */
    int32_t field_0c;  /* +0x0c: untouched by TouchEvent */
    int32_t index;     /* +0x10 */
} LocalInputEvent;

/* Minimal vtable prefix for dbg_csol (slot +0x0c is the log/output method). */
typedef struct DbgConsoleVtable {
    void *slot_00;
    void *slot_04;
    void *slot_08;
    void (*output)(void *self, const char *msg); /* +0x0c */
} DbgConsoleVtable;

typedef struct DbgConsole {
    const DbgConsoleVtable *vtable;
} DbgConsole;

/* Resolved external callees. */
extern void _Z15ImportGLLibraryv(void);                      /* @0x28fce4 */
extern void setJNIEnv(JNIEnv *env);                          /* @0x290614 */
extern void alcResumeCurrentDevice(void);                    /* @0x0b6d54 (PLT) */
extern void alcPauseCurrentDevice(void);                     /* @0x0b6d60 (PLT) */
extern void _Z17ForgetAllGamePadsv(void);                    /* @0x18e8ec */
extern void RaiseOSPauseEvent(void);                         /* @0x159d44 */
extern void _Z23RegisterAndroidKeyEventii(int32_t a, int32_t b); /* @0x18ef50 */

/* Resolved external globals. */
extern int32_t g_UsingGL2;                                   /* @0x3f26dc (.data, init=1) */
extern uint8_t g_fFlip;                                      /* @0x3f26c8 (.data, init=1) */
extern DbgConsole *dbg_csol;                                 /* @0x3eb70c (.data.rel.ro, init=0x47a118) */
extern uint8_t g_AndroidResume;                              /* @0x7577bc (.bss) */
extern int32_t g_DeviceWidth;                                /* @0x3f26c0 (.data, init=1024) */
extern int32_t g_DeviceHeight;                               /* @0x3f26bc (.data, init=768) */
extern LocalInputEvent g_localInputEvents[128];              /* @0x756d48 (.bss, 2560 B) */
extern int32_t g_DoMouseButton[10];                          /* @0x535700 (.bss, 40 B) */
extern int32_t g_MousePosX[10];                              /* @0x53468c (.bss, 40 B) */
extern int32_t g_MousePosY[10];                              /* @0x534664 (.bss, 40 B) */
extern int32_t g_MouseX;                                     /* @0x5346b8 (.bss, 4 B; stored via vstr after vcvt.s32.f32) */
extern int32_t g_MouseY;                                     /* @0x5346b4 (.bss, 4 B; stored via vstr after vcvt.s32.f32) */

/*
 * Java_com_yoyogames_runner_RunnerJNILib_initGLFuncs
 * Entry: 0x00294c18, Size: 32 B
 */
jint Java_com_yoyogames_runner_RunnerJNILib_initGLFuncs(
    JNIEnv *env, jclass clazz, jint using_gl2)
{
    (void)env;
    (void)clazz;
    /* @0x294c1c..0x294c24 */
    g_UsingGL2 = using_gl2;
    /* @0x294c28 */
    _Z15ImportGLLibraryv();
    /* @0x294c2c..0x294c30: re-reads g_UsingGL2 in case ImportGLLibrary() modified it */
    return g_UsingGL2;
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_canFlip
 * Entry: 0x00294c38, Size: 20 B
 */
jboolean Java_com_yoyogames_runner_RunnerJNILib_canFlip(
    JNIEnv *env, jclass clazz)
{
    (void)env;
    (void)clazz;
    /* @0x294c38..0x294c44: ldrb r0, [g_fFlip] */
    return g_fFlip;
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_KeyEvent
 * Entry: 0x00292640, Size: 32 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_KeyEvent(
    JNIEnv *env, jclass clazz, jint action, jint key_code)
{
    (void)clazz;
    /* @0x292644..0x29264c */
    setJNIEnv(env);
    /* @0x292650..0x29265c: tail-call */
    _Z23RegisterAndroidKeyEventii(action, key_code);
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_Pause
 * Entry: 0x002925d4, Size: 64 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_Pause(
    JNIEnv *env, jclass clazz)
{
    (void)clazz;
    /* @0x2925d8 */
    setJNIEnv(env);
    /* @0x2925dc..0x2925f8: .rodata string @0x358f64 ("C++ Pause\n") */
    dbg_csol->vtable->output(dbg_csol, "C++ Pause\n");
    /* @0x2925fc */
    alcPauseCurrentDevice();
    /* @0x292600 */
    _Z17ForgetAllGamePadsv();
    /* @0x292604..0x292608: tail-call */
    RaiseOSPauseEvent();
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_Resume
 * Entry: 0x00292588, Size: 76 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_Resume(
    JNIEnv *env, jclass clazz)
{
    (void)clazz;
    /* @0x29258c */
    setJNIEnv(env);
    /* @0x292590 */
    alcResumeCurrentDevice();
    /* @0x292594..0x2925b0: .rodata string @0x358f58 ("C++ Resume\n") */
    dbg_csol->vtable->output(dbg_csol, "C++ Resume\n");
    /* @0x2925b4..0x2925c0 */
    g_AndroidResume = 1;
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_TouchEvent
 * Entry: 0x00291c6c, Size: 468 B
 *
 * Clamps float (x, y) to [0, g_DeviceWidth - 1] x [0, g_DeviceHeight - 1]
 * (NaN passes through vcmp.f32/vcmpe.f32 without setting MI/GE as expected),
 * truncates both to int32_t, updates legacy mouse/touch position arrays when
 * (uint32_t)index <= 9, unconditionally writes x/y/index into
 * g_localInputEvents[index] (no bounds check on index in the binary), and
 * maps Android MotionEvent action kinds 0/5 -> 0x80000003 (down), 2 ->
 * 0x80000002 (move), and 1/6 -> 0 (up) while updating g_DoMouseButton[index]
 * when (uint32_t)index <= 9.
 */
void Java_com_yoyogames_runner_RunnerJNILib_TouchEvent(
    JNIEnv *env, jclass clazz, jint kind, jint index, jfloat x, jfloat y)
{
    (void)clazz;
    /* @0x291c74..0x291c84 */
    setJNIEnv(env);

    /* @0x291c90..0x291ca8: clamp x lower bound to 0.0f (vcmp + vmovmi) */
    if (x < 0.0f) {
        x = 0.0f;
    }
    /* @0x291cac..0x291cd4: clamp x upper bound to g_DeviceWidth - 1 (vcmpe + GE) */
    int32_t dev_w = g_DeviceWidth;
    if (x >= (float)dev_w) {
        x = (float)(dev_w - 1);
    }

    /* @0x291c9c..0x291ce4: clamp y lower bound to 0.0f (vcmp + vmovmi) */
    if (y < 0.0f) {
        y = 0.0f;
    }
    /* @0x291cdc..0x291d00: clamp y upper bound to g_DeviceHeight - 1 (vcmpe + GE) */
    int32_t dev_h = g_DeviceHeight;
    if (y >= (float)dev_h) {
        y = (float)(dev_h - 1);
    }

    /* @0x291cf0, @0x291d08: convert x in-place via vcvt.s32.f32 */
    int32_t ix = (int32_t)x;
    int32_t iy;

    /* @0x291d04..0x291d0c */
    if ((uint32_t)index <= 9u) {
        /* @0x291d7c..0x291e14: convert y in-place via vcvt.s32.f32 */
        iy = (int32_t)y;
        if (index == 0) {
            /* @0x291df8..0x291e10: stores int32_t bit patterns via vstr */
            g_MouseX = ix;
            g_MouseY = iy;
        }
        /* @0x291d8c..0x291da0 */
        g_MousePosX[index] = ix;
        g_MousePosY[index] = iy;
    } else {
        /* @0x291d10..0x291d14 */
        iy = (int32_t)y;
    }

    /* @0x291d18..0x291d30: QUIRK — no bounds check on index */
    LocalInputEvent *ev = &g_localInputEvents[index];
    ev->x = ix;
    ev->y = iy;
    ev->index = index;

    /* @0x291d34..0x291df0: jump table for kind in 0..6 */
    switch ((uint32_t)kind) {
    case 0u: /* ACTION_DOWN */
    case 5u: /* ACTION_POINTER_DOWN */
        /* @0x291dd0..0x291df0 */
        ev->type = (int32_t)0x80000003u; /* -2147483645 */
        if ((uint32_t)index <= 9u) {
            g_DoMouseButton[index] = 1;
        }
        break;
    case 2u: /* ACTION_MOVE */
        /* @0x291da8..0x291dcc */
        ev->type = (int32_t)0x80000002u; /* -2147483646 */
        if ((uint32_t)index <= 9u) {
            g_DoMouseButton[index] = 1;
        }
        break;
    case 1u: /* ACTION_UP */
    case 6u: /* ACTION_POINTER_UP */
        /* @0x291d5c..0x291d70 */
        ev->type = 0;
        if ((uint32_t)index <= 9u) {
            g_DoMouseButton[index] = 0;
        }
        break;
    default: /* 3, 4, or >6: ev->type and g_DoMouseButton untouched */
        /* @0x291d3c, @0x291d4c, @0x291d50 -> @0x291d74 */
        break;
    }
}
