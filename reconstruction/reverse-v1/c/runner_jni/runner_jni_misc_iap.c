/*
 * Semantic C intermediate recovery of Batch C (11 functions, 628 B total) of
 * RunnerJNILib native JNI entry points from libyoyo_armv7.so
 * (SHA-256: 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a).
 *
 * Functions:
 *   - Java_com_yoyogames_runner_RunnerJNILib_IAPStoreLoadEvent        (0x00294ac0,  24 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_IAPRestoreEvent          (0x00294be0,  24 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_IAPConsumeEvent          (0x00294b88,  88 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_IAPProductDetailsReceived (0x00294ad8, 88 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_IAPProductPurchaseEvent  (0x00294b30,  88 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_GetAppID                 (0x00292614,  44 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_GetSaveFileName          (0x00292968, 172 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_SetAchievementsAvailable (0x00292a7c,  28 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_BackKeyLongPressEvent    (0x00292f5c,  40 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_iCadeEventDispatch       (0x00294bf8,  16 B)
 *   - Java_com_yoyogames_runner_RunnerJNILib_registerGamepadConnected (0x00294c08,  16 B)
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
 * Original quirks and bugs are faithfully preserved and documented inline.
 */

#include <stdbool.h>
#include <stdint.h>

typedef int32_t jint;
typedef uint8_t jboolean;
typedef void *jclass;
typedef void *jstring;

/* Minimal ARM32 JNINativeInterface_ table covering slots used by Batch C. */
typedef struct JNINativeInterface_ {
    void *reserved_00[167];
    jstring (*NewStringUTF)(const struct JNINativeInterface_ **env, const char *bytes);                       /* +0x29c */
    void *reserved_2a0;
    const char *(*GetStringUTFChars)(const struct JNINativeInterface_ **env, jstring str, jboolean *isCopy);  /* +0x2a4 */
    void (*ReleaseStringUTFChars)(const struct JNINativeInterface_ **env, jstring str, const char *chars);    /* +0x2a8 */
} JNINativeInterface_;

typedef const JNINativeInterface_ *JNIEnv;

/* Resolved external callees. */
extern void setJNIEnv(JNIEnv *env);                                                   /* @0x00290614 */
extern void _Z19YYIAPStoreLoadEventi(int32_t status);                                 /* @0x00155630 */
extern void _Z17YYIAPRestoreEventi(int32_t status);                                   /* @0x001556a8 */
extern void _Z17YYIAPConsumeEventPKc(const char *data);                               /* @0x0015556c */
extern void _Z27YYIAPProductDetailsReceivedPKc(const char *data);                     /* @0x001553e8 */
extern void _Z18YYIAPPurchaseEventPKc(const char *data);                              /* @0x001554ac */
extern void _ZN8LoadSave16_GetSaveFileNameEPciPKc(
    char *out_buf, int32_t max_len, const char *file_name);                           /* @0x0018f964 */
extern void _Z21Set_AchievementSystemb(bool available);                               /* @0x00159a60 */
extern void _Z14YYGML_game_endv(void);                                                /* @0x0010c320 */
extern void _Z19iCadeSetButtonStateib(int32_t button, bool state);                    /* @0x001908f0 */
extern void _Z31RegisterAndroidGamepadConnectediii(
    int32_t arg0, int32_t arg1, int32_t arg2);                                        /* @0x00190874 */

/* Resolved external globals. */
extern uint8_t g_bLaunchedFromPlayer;                                                 /* @0x007590d2 (.bss, GOT 0x003edc38) */

/*
 * Java_com_yoyogames_runner_RunnerJNILib_IAPStoreLoadEvent
 * Entry: 0x00294ac0, Size: 24 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_IAPStoreLoadEvent(
    JNIEnv *env, jclass clazz, jint status)
{
    (void)clazz;
    /* @0x294ac4..0x294ac8 */
    setJNIEnv(env);
    /* @0x294acc..0x294ad4: tail-call */
    _Z19YYIAPStoreLoadEventi(status);
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_IAPRestoreEvent
 * Entry: 0x00294be0, Size: 24 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_IAPRestoreEvent(
    JNIEnv *env, jclass clazz, jint status)
{
    (void)clazz;
    /* @0x294be4..0x294be8 */
    setJNIEnv(env);
    /* @0x294bec..0x294bf4: tail-call */
    _Z17YYIAPRestoreEventi(status);
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_IAPConsumeEvent
 * Entry: 0x00294b88, Size: 88 B
 *
 * Quirk (preserved): neither data_str (before GetStringUTFChars) nor utf
 * (before _Z17YYIAPConsumeEventPKc) is null-checked, even though
 * ReleaseStringUTFChars is guarded with (utf != NULL && data_str != NULL).
 */
void Java_com_yoyogames_runner_RunnerJNILib_IAPConsumeEvent(
    JNIEnv *env, jclass clazz, jstring data_str)
{
    (void)clazz;
    /* @0x294b8c..0x294b94 */
    setJNIEnv(env);
    /* @0x294b98..0x294bb0: vtable +0x2a4 (GetStringUTFChars, isCopy = NULL) */
    const char *utf = (*env)->GetStringUTFChars(env, data_str, (jboolean *)0);
    /* @0x294bb4 */
    _Z17YYIAPConsumeEventPKc(utf);
    /* @0x294bb8..0x294bdc: vtable +0x2a8 (ReleaseStringUTFChars) */
    if (utf != (const char *)0 && data_str != (jstring)0) {
        (*env)->ReleaseStringUTFChars(env, data_str, utf);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_IAPProductDetailsReceived
 * Entry: 0x00294ad8, Size: 88 B
 *
 * Quirk (preserved): neither data_str (before GetStringUTFChars) nor utf
 * (before _Z27YYIAPProductDetailsReceivedPKc) is null-checked, even though
 * ReleaseStringUTFChars is guarded with (utf != NULL && data_str != NULL).
 */
void Java_com_yoyogames_runner_RunnerJNILib_IAPProductDetailsReceived(
    JNIEnv *env, jclass clazz, jstring data_str)
{
    (void)clazz;
    /* @0x294adc..0x294ae4 */
    setJNIEnv(env);
    /* @0x294ae8..0x294b00: vtable +0x2a4 (GetStringUTFChars, isCopy = NULL) */
    const char *utf = (*env)->GetStringUTFChars(env, data_str, (jboolean *)0);
    /* @0x294b04 */
    _Z27YYIAPProductDetailsReceivedPKc(utf);
    /* @0x294b08..0x294b2c: vtable +0x2a8 (ReleaseStringUTFChars) */
    if (utf != (const char *)0 && data_str != (jstring)0) {
        (*env)->ReleaseStringUTFChars(env, data_str, utf);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_IAPProductPurchaseEvent
 * Entry: 0x00294b30, Size: 88 B
 *
 * Quirk (preserved): neither data_str (before GetStringUTFChars) nor utf
 * (before _Z18YYIAPPurchaseEventPKc) is null-checked, even though
 * ReleaseStringUTFChars is guarded with (utf != NULL && data_str != NULL).
 */
void Java_com_yoyogames_runner_RunnerJNILib_IAPProductPurchaseEvent(
    JNIEnv *env, jclass clazz, jstring data_str)
{
    (void)clazz;
    /* @0x294b34..0x294b3c */
    setJNIEnv(env);
    /* @0x294b40..0x294b58: vtable +0x2a4 (GetStringUTFChars, isCopy = NULL) */
    const char *utf = (*env)->GetStringUTFChars(env, data_str, (jboolean *)0);
    /* @0x294b5c */
    _Z18YYIAPPurchaseEventPKc(utf);
    /* @0x294b60..0x294b84: vtable +0x2a8 (ReleaseStringUTFChars) */
    if (utf != (const char *)0 && data_str != (jstring)0) {
        (*env)->ReleaseStringUTFChars(env, data_str, utf);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_GetAppID
 * Entry: 0x00292614, Size: 44 B
 *
 * Quirk (preserved): returns hardcoded literal "com.yoyogames.runner"
 * (.rodata @0x00358f70) instead of querying the Android package/app ID.
 */
jstring Java_com_yoyogames_runner_RunnerJNILib_GetAppID(
    JNIEnv *env, jclass clazz)
{
    (void)clazz;
    /* @0x292618..0x29261c */
    setJNIEnv(env);
    /* @0x292620..0x292638: vtable +0x29c (NewStringUTF), literal @0x00358f70 */
    return (*env)->NewStringUTF(env, "com.yoyogames.runner");
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_GetSaveFileName
 * Entry: 0x00292968, Size: 172 B
 *
 * Stack frame (520 B): 4 B alignment + char out_buf[512] at sp+4 + 4 B stack
 * canary at sp+0x204 (from __stack_chk_guard via GOT 0x003ed958, failure calls
 * __stack_chk_fail@plt at 0x000b65d4).
 *
 * Quirk (preserved): neither file_name (before GetStringUTFChars) nor utf
 * (before LoadSave::_GetSaveFileName) is null-checked, even though
 * ReleaseStringUTFChars is guarded with (utf != NULL && file_name != NULL).
 * Also passes 0x1ff (511) without pre-zeroing or explicitly setting out_buf[511].
 */
jstring Java_com_yoyogames_runner_RunnerJNILib_GetSaveFileName(
    JNIEnv *env, jclass clazz, jstring file_name)
{
    char out_buf[512];

    (void)clazz;
    /* @0x29298c */
    setJNIEnv(env);
    /* @0x292990..0x2929a4: vtable +0x2a4 (GetStringUTFChars, isCopy = NULL) */
    const char *utf = (*env)->GetStringUTFChars(env, file_name, (jboolean *)0);
    /* @0x2929a8..0x2929b8: max_len = 0x1ff (511) */
    _ZN8LoadSave16_GetSaveFileNameEPciPKc(out_buf, 511, utf);
    /* @0x2929bc..0x2929dc: vtable +0x2a8 (ReleaseStringUTFChars) */
    if (utf != (const char *)0 && file_name != (jstring)0) {
        (*env)->ReleaseStringUTFChars(env, file_name, utf);
    }
    /* @0x2929e0..0x2929f0: vtable +0x29c (NewStringUTF) */
    return (*env)->NewStringUTF(env, out_buf);
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_SetAchievementsAvailable
 * Entry: 0x00292a7c, Size: 28 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_SetAchievementsAvailable(
    JNIEnv *env, jclass clazz, jboolean available)
{
    (void)clazz;
    /* @0x292a80..0x292a84 */
    setJNIEnv(env);
    /* @0x292a88..0x292a94: adds/movne normalizes non-zero to 1, tail-call */
    _Z21Set_AchievementSystemb(available != 0);
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_BackKeyLongPressEvent
 * Entry: 0x00292f5c, Size: 40 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_BackKeyLongPressEvent(
    JNIEnv *env, jclass clazz)
{
    (void)clazz;
    /* @0x292f60 */
    setJNIEnv(env);
    /* @0x292f64..0x292f7c: ldrb from g_bLaunchedFromPlayer (GOT 0x003edc38) */
    if (g_bLaunchedFromPlayer != 0) {
        _Z14YYGML_game_endv();
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_iCadeEventDispatch
 * Entry: 0x00294bf8, Size: 16 B
 *
 * Quirk (preserved): does NOT call setJNIEnv(env).
 */
void Java_com_yoyogames_runner_RunnerJNILib_iCadeEventDispatch(
    JNIEnv *env, jclass clazz, jint button, jboolean state)
{
    (void)env;
    (void)clazz;
    /* @0x294bf8..0x294c04: adds/movne normalizes non-zero to 1, tail-call */
    _Z19iCadeSetButtonStateib(button, state != 0);
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_registerGamepadConnected
 * Entry: 0x00294c08, Size: 16 B
 *
 * Quirk (preserved): does NOT call setJNIEnv(env). Forwards Java args
 * (r2, r3, [sp]) directly as (r0, r1, r2) in a tail-call.
 */
void Java_com_yoyogames_runner_RunnerJNILib_registerGamepadConnected(
    JNIEnv *env, jclass clazz, jint arg0, jint arg1, jint arg2)
{
    (void)env;
    (void)clazz;
    /* @0x294c08..0x294c14: tail-call */
    _Z31RegisterAndroidGamepadConnectediii(arg0, arg1, arg2);
}
