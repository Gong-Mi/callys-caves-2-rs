/*
 * Semantic C intermediate recovery of Batch A (12 functions) of RunnerJNILib
 * DS map/list, version map, and SetKeyValue native JNI entry points from
 * libyoyo_armv7.so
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

#include <stddef.h>
#include <stdint.h>

/* Minimal JNI types matching Android ARMv7 JNINativeInterface vtable offsets. */
typedef void *jclass;
typedef void *jobject;
typedef void *jstring;
typedef void *jobjectArray;
typedef void *jdoubleArray;
typedef int32_t jint;
typedef uint8_t jboolean;
typedef double jdouble;

typedef struct JNINativeInterface_ {
    void *pad_00[23]; /* 0x000..0x058 */
    void (*DeleteLocalRef)(const struct JNINativeInterface_ **env, jobject obj); /* +0x05c */
    void *pad_060[145]; /* 0x060..0x2a0 */
    const char *(*GetStringUTFChars)(const struct JNINativeInterface_ **env, jstring str, jboolean *isCopy); /* +0x2a4 */
    void (*ReleaseStringUTFChars)(const struct JNINativeInterface_ **env, jstring str, const char *chars); /* +0x2a8 */
    jint (*GetArrayLength)(const struct JNINativeInterface_ **env, void *array); /* +0x2ac */
    void *pad_2b0; /* 0x2b0 */
    jobject (*GetObjectArrayElement)(const struct JNINativeInterface_ **env, jobjectArray array, jint index); /* +0x2b4 */
    void *pad_2b8[16]; /* 0x2b8..0x2f4 */
    jdouble *(*GetDoubleArrayElements)(const struct JNINativeInterface_ **env, jdoubleArray array, jboolean *isCopy); /* +0x2f8 */
    void *pad_2fc[7]; /* 0x2fc..0x314 */
    void (*ReleaseDoubleArrayElements)(const struct JNINativeInterface_ **env, jdoubleArray array, jdouble *elems, jint mode); /* +0x318 */
} JNINativeInterface_;

typedef const JNINativeInterface_ *JNIEnv;

#define JNI_ABORT 2

/* Minimal vtable prefix for dbg_csol (slot +0x0c is printf-style output). */
typedef struct DbgConsoleVtable {
    void *slot_00;
    void *slot_04;
    void *slot_08;
    void (*output)(void *self, const char *fmt, ...); /* +0x0c */
} DbgConsoleVtable;

typedef struct DbgConsole {
    const DbgConsoleVtable *vtable;
} DbgConsole;

/* Resolved external callees. */
extern void setJNIEnv(JNIEnv *env);                                        /* @0x290614 */
extern jint dsMapCreate(void);                                             /* @0x101818 */
extern jint dsListCreate(void);                                            /* @0x101b9c */
extern void dsMapAddString(jint map, const char *key, const char *val);    /* @0x1019f4 */
extern void dsMapAddInt(jint map, const char *key, jint val);              /* @0x101850 */
extern void dsListAddString(jint list, const char *val);                   /* @0x101d20 */
extern void dsListAddInt(jint list, jint val);                             /* @0x101c18 */
extern void _Z19F_DsMapAdd_InternaliPcd(jint map, const char *key, double val);       /* @0x104d94 */
extern void _Z19F_DsMapAdd_InternaliPcS_(jint map, const char *key, const char *val); /* @0x104f64 */
extern void _Z24CreateAsynEventWithDSMapii(jint ds_map, jint event_index); /* @0x18da04 */
extern jint _Z11CreateDsMapiz(jint count, ...);                            /* @0x20bdc0 */
extern char *strdup(const char *s);                                        /* @0x0b6640 (PLT) */

/* Resolved external globals (referenced by SetKeyValue via GOT base 0x3f1c58). */
extern DbgConsole *dbg_csol;           /* @0x3eb70c (GOT 0x3ed71c, .data.rel.ro) */
extern char *g_RegionSetting;          /* @0x3f77f8 (GOT 0x3efedc, .data) */
extern uint8_t g_fAndroidIsTablet;     /* @0x756bf0 (GOT 0x3efeac, .bss) */
extern char *tempdir;                  /* @0x755288 (GOT 0x3f13c8, .bss) */
extern char *g_LanguageSetting;        /* @0x3f77fc (GOT 0x3efed8, .data) */
extern float g_DPIX;                   /* @0x756bec (GOT 0x3efee0, .bss) */
extern float g_DPIY;                   /* @0x756be8 (GOT 0x3efee4, .bss) */
extern double g_fOSVersionNum;         /* @0x3f2368 (GOT 0x3efea0, .data) */
extern char *g_pOSVersion;             /* @0x484ce4 (GOT 0x3f1970, .bss) */

/*
 * Java_com_yoyogames_runner_RunnerJNILib_dsMapCreate
 * Entry: 0x00292a98, Size: 16 B
 */
jint Java_com_yoyogames_runner_RunnerJNILib_dsMapCreate(
    JNIEnv *env, jclass clazz)
{
    (void)clazz;
    /* @0x292a9c */
    setJNIEnv(env);
    /* @0x292aa4: tail-call */
    return dsMapCreate();
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_dsListCreate
 * Entry: 0x00292aa8, Size: 16 B
 */
jint Java_com_yoyogames_runner_RunnerJNILib_dsListCreate(
    JNIEnv *env, jclass clazz)
{
    (void)clazz;
    /* @0x292aac */
    setJNIEnv(env);
    /* @0x292ab4: tail-call */
    return dsListCreate();
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_dsMapAddString
 * Entry: 0x00292ab8, Size: 176 B
 *
 * Quirk: calls GetStringUTFChars unconditionally without null-checking jkey/jval,
 * forwards possibly-NULL pointers to dsMapAddString, and only checks (cstr && jstr)
 * before ReleaseStringUTFChars.
 */
void Java_com_yoyogames_runner_RunnerJNILib_dsMapAddString(
    JNIEnv *env, jclass clazz, jint map, jstring jkey, jstring jval)
{
    const char *key;
    const char *val;

    (void)clazz;
    /* @0x292acc */
    setJNIEnv(env);
    /* @0x292ad0..0x292ae4 */
    key = (*env)->GetStringUTFChars(env, jkey, NULL);
    /* @0x292ae8..0x292b00 */
    val = (*env)->GetStringUTFChars(env, jval, NULL);
    /* @0x292b04..0x292b14 */
    dsMapAddString(map, key, val);
    /* @0x292b18..0x292b64 */
    if (key != NULL && jkey != NULL) {
        (*env)->ReleaseStringUTFChars(env, jkey, key);
    }
    /* @0x292b24..0x292b48 */
    if (val != NULL && jval != NULL) {
        (*env)->ReleaseStringUTFChars(env, jval, val);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_dsMapAddInt
 * Entry: 0x00292b68, Size: 108 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_dsMapAddInt(
    JNIEnv *env, jclass clazz, jint map, jstring jkey, jint val)
{
    const char *key;

    (void)clazz;
    /* @0x292b7c */
    setJNIEnv(env);
    /* @0x292b80..0x292b94 */
    key = (*env)->GetStringUTFChars(env, jkey, NULL);
    /* @0x292b98..0x292ba8 */
    dsMapAddInt(map, key, val);
    /* @0x292bac..0x292bd0 */
    if (key != NULL && jkey != NULL) {
        (*env)->ReleaseStringUTFChars(env, jkey, key);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_dsListAddString
 * Entry: 0x00292bd4, Size: 100 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_dsListAddString(
    JNIEnv *env, jclass clazz, jint list, jstring jval)
{
    const char *val;

    (void)clazz;
    /* @0x292be4 */
    setJNIEnv(env);
    /* @0x292be8..0x292bfc */
    val = (*env)->GetStringUTFChars(env, jval, NULL);
    /* @0x292c00..0x292c0c */
    dsListAddString(list, val);
    /* @0x292c10..0x292c34 */
    if (val != NULL && jval != NULL) {
        (*env)->ReleaseStringUTFChars(env, jval, val);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_dsListAddInt
 * Entry: 0x00292c38, Size: 32 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_dsListAddInt(
    JNIEnv *env, jclass clazz, jint list, jint val)
{
    (void)clazz;
    /* @0x292c44 */
    setJNIEnv(env);
    /* @0x292c54: tail-call */
    dsListAddInt(list, val);
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_DsMapAddDouble
 * Entry: 0x00293c20, Size: 112 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_DsMapAddDouble(
    JNIEnv *env, jclass clazz, jint map, jstring jkey, jdouble val)
{
    const char *key;

    (void)clazz;
    /* @0x293c34 */
    setJNIEnv(env);
    /* @0x293c38..0x293c4c */
    key = (*env)->GetStringUTFChars(env, jkey, NULL);
    /* @0x293c50..0x293c64 */
    _Z19F_DsMapAdd_InternaliPcd(map, key, val);
    /* @0x293c68..0x293c8c */
    if (key != NULL && jkey != NULL) {
        (*env)->ReleaseStringUTFChars(env, jkey, key);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_DsMapAddString
 * Entry: 0x00293c90, Size: 176 B
 *
 * Same contract as dsMapAddString but dispatches to F_DsMapAdd_Internal(int, char*, char*).
 */
void Java_com_yoyogames_runner_RunnerJNILib_DsMapAddString(
    JNIEnv *env, jclass clazz, jint map, jstring jkey, jstring jval)
{
    const char *key;
    const char *val;

    (void)clazz;
    /* @0x293ca4 */
    setJNIEnv(env);
    /* @0x293ca8..0x293cbc */
    key = (*env)->GetStringUTFChars(env, jkey, NULL);
    /* @0x293cc0..0x293cd8 */
    val = (*env)->GetStringUTFChars(env, jval, NULL);
    /* @0x293cdc..0x293cec */
    _Z19F_DsMapAdd_InternaliPcS_(map, key, val);
    /* @0x293cf0..0x293d3c */
    if (key != NULL && jkey != NULL) {
        (*env)->ReleaseStringUTFChars(env, jkey, key);
    }
    /* @0x293cfc..0x293d20 */
    if (val != NULL && jval != NULL) {
        (*env)->ReleaseStringUTFChars(env, jval, val);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_CreateAsynEventWithDSMap
 * Entry: 0x00293d40, Size: 32 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_CreateAsynEventWithDSMap(
    JNIEnv *env, jclass clazz, jint ds_map, jint event_index)
{
    (void)clazz;
    /* @0x293d4c */
    setJNIEnv(env);
    /* @0x293d5c: tail-call */
    _Z24CreateAsynEventWithDSMapii(ds_map, event_index);
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_jCreateDsMap
 * Entry: 0x00293d60, Size: 700 B
 *
 * Quirks preserved from original binary:
 * - If jkeys == NULL, returns CreateDsMap(0) immediately without inspecting jstrings/jdoubles.
 * - If jdoubles == NULL, is_copy (sp+0x2f) and doubles (sp+0x24) are left uninitialized.
 *   At exit (@0x293fb8), is_copy == 1 is tested unconditionally; if the uninitialized byte
 *   happens to be 1, ReleaseDoubleArrayElements(env, NULL, uninit, JNI_ABORT) is called.
 * - If jdoubles != NULL and is_copy != 1 (i.e. JNI_FALSE / pinned array),
 *   ReleaseDoubleArrayElements is NOT called.
 * - DeleteLocalRef(env, key_obj) is only called if GetStringUTFChars returned non-NULL,
 *   and DeleteLocalRef(env, val_obj) is only called if its GetStringUTFChars returned non-NULL;
 *   otherwise those local references are leaked.
 * - key_chars may be NULL when passed to F_DsMapAdd_Internal.
 */
jint Java_com_yoyogames_runner_RunnerJNILib_jCreateDsMap(
    JNIEnv *env, jclass clazz, jobjectArray jkeys, jobjectArray jstrings, jdoubleArray jdoubles)
{
    jboolean is_copy;       /* @sp+0x2f (uninitialized if jdoubles == NULL) */
    jdouble *doubles;       /* @sp+0x24 (uninitialized if jdoubles == NULL) */
    jint keys_len;
    jint strings_len;
    jint doubles_len;
    jint map;
    jint i;

    (void)clazz;
    /* @0x293d74 */
    setJNIEnv(env);

    /* @0x293d78..0x293d80, @0x294010..0x294018 */
    if (jkeys == NULL) {
        return _Z11CreateDsMapiz(0);
    }

    /* @0x293d84..0x293da8 */
    if (jdoubles != NULL) {
        doubles = (*env)->GetDoubleArrayElements(env, jdoubles, &is_copy);
    }

    /* @0x293dac..0x293dc0 */
    keys_len = (*env)->GetArrayLength(env, jkeys);

    /* @0x293dc0..0x293de4, @0x293fd0..0x293fd4 */
    if (jstrings != NULL) {
        strings_len = (*env)->GetArrayLength(env, jstrings);
    } else {
        strings_len = 0;
    }

    /* @0x293de4..0x293e08, @0x293fd8..0x293fec */
    if (jdoubles != NULL) {
        doubles_len = (*env)->GetArrayLength(env, jdoubles);
    } else {
        doubles_len = 0;
    }

    /* @0x293e0c..0x293e10 */
    map = _Z11CreateDsMapiz(0);

    /* @0x293e14..0x293fb4 */
    for (i = 0; i < keys_len; i++) {
        jstring key_obj;
        const char *key_chars;
        jstring val_obj = NULL;
        const char *val_chars = NULL;

        /* @0x293ed4..0x293efc, @0x293e40..0x293e60 */
        key_obj = (jstring)(*env)->GetObjectArrayElement(env, jkeys, i);
        if (key_obj != NULL) {
            key_chars = (*env)->GetStringUTFChars(env, key_obj, NULL);
        } else {
            key_chars = NULL;
        }

        /* @0x293e64..0x293e7c, @0x293f60..0x293fb4 */
        if (jstrings != NULL && i < strings_len) {
            val_obj = (jstring)(*env)->GetObjectArrayElement(env, jstrings, i);
            if (val_obj != NULL) {
                val_chars = (*env)->GetStringUTFChars(env, val_obj, NULL);
                if (val_chars != NULL) {
                    _Z19F_DsMapAdd_InternaliPcS_(map, key_chars, val_chars);
                    goto release_refs;
                }
            }
        }

        /* @0x293e88..0x293eac */
        {
            double d = (doubles_len > i) ? doubles[i] : 0.0;
            _Z19F_DsMapAdd_InternaliPcd(map, key_chars, d);
        }

    release_refs:
        /* @0x293eb0..0x293eb4, @0x293f30..0x293f5c */
        if (key_chars != NULL) {
            (*env)->ReleaseStringUTFChars(env, key_obj, key_chars);
            (*env)->DeleteLocalRef(env, key_obj);
        }
        /* @0x293eb8..0x293ebc, @0x293f00..0x293f2c */
        if (val_chars != NULL) {
            (*env)->ReleaseStringUTFChars(env, val_obj, val_chars);
            (*env)->DeleteLocalRef(env, val_obj);
        }
    }

    /* @0x293fb8..0x293fc0, @0x293ff0..0x29400c */
    if (is_copy == 1) {
        (*env)->ReleaseDoubleArrayElements(env, jdoubles, doubles, JNI_ABORT);
    }

    /* @0x293fc4..0x293fcc */
    return map;
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_CreateVersionDSMap
 * Entry: 0x00293778, Size: 1192 B
 *
 * Literal pool constants:
 *   @0x293be8: 0.0 (double dummy for string entries)
 *   @0x293bf0 -> @0x349914: "MODEL"
 *   @0x293bf4 -> @0x3498fc: "RELEASE"
 *   @0x293bf8 -> @0x349964: "CPU_ABI"
 *   @0x293bfc -> @0x34992c: "DEVICE"
 *   @0x293c00 -> @0x349944: "MANUFACTURER"
 *   @0x293c04 -> @0x3499b4: "BOARD"
 *   @0x293c08 -> @0x34997c: "CPU_ABI2"
 *   @0x293c0c -> @0x349998: "BOOTLOADER"
 *   @0x293c10 -> @0x3499e4: "VERSION_NAME"
 *   @0x293c14 -> @0x3499cc: "VERSION"
 *   @0x293c18 -> @0x349a00: "REGION"
 *   @0x293c1c -> @0x3498e4: "SDK_INT"
 *
 * Quirk: jversion_name ([sp+0x11c]) is fetched via GetStringUTFChars before
 * jregion ([sp+0x118]), though both are inserted under their matching keys
 * ("REGION" and "VERSION_NAME") and released in parameter order.
 */
jint Java_com_yoyogames_runner_RunnerJNILib_CreateVersionDSMap(
    JNIEnv *env,
    jclass clazz,
    jint sdk_int,
    jstring jrelease,
    jstring jmodel,
    jstring jdevice,
    jstring jmanufacturer,
    jstring jcpu_abi,
    jstring jcpu_abi2,
    jstring jbootloader,
    jstring jboard,
    jstring jversion,
    jstring jregion,
    jstring jversion_name)
{
    const char *release;
    const char *model;
    const char *device;
    const char *manufacturer;
    const char *cpu_abi;
    const char *cpu_abi2;
    const char *bootloader;
    const char *board;
    const char *version;
    const char *version_name;
    const char *region;
    jint map;

    (void)clazz;
    /* @0x29378c */
    setJNIEnv(env);

    /* @0x293790..0x2938bc */
    release = (*env)->GetStringUTFChars(env, jrelease, NULL);
    model = (*env)->GetStringUTFChars(env, jmodel, NULL);
    device = (*env)->GetStringUTFChars(env, jdevice, NULL);
    manufacturer = (*env)->GetStringUTFChars(env, jmanufacturer, NULL);
    cpu_abi = (*env)->GetStringUTFChars(env, jcpu_abi, NULL);
    cpu_abi2 = (*env)->GetStringUTFChars(env, jcpu_abi2, NULL);
    bootloader = (*env)->GetStringUTFChars(env, jbootloader, NULL);
    board = (*env)->GetStringUTFChars(env, jboard, NULL);
    version = (*env)->GetStringUTFChars(env, jversion, NULL);
    /* Fetch order swapped vs parameter order (@0x293888..0x2938bc) */
    version_name = (*env)->GetStringUTFChars(env, jversion_name, NULL);
    region = (*env)->GetStringUTFChars(env, jregion, NULL);

    /* @0x2938c0..0x2939dc */
    map = _Z11CreateDsMapiz(
        12,
        "SDK_INT", (double)sdk_int, (const char *)NULL,
        "RELEASE", 0.0, release,
        "MODEL", 0.0, model,
        "DEVICE", 0.0, device,
        "MANUFACTURER", 0.0, manufacturer,
        "CPU_ABI", 0.0, cpu_abi,
        "CPU_ABI2", 0.0, cpu_abi2,
        "BOOTLOADER", 0.0, bootloader,
        "BOARD", 0.0, board,
        "VERSION", 0.0, version,
        "REGION", 0.0, region,
        "VERSION_NAME", 0.0, version_name);

    /* @0x2939e0..0x293be0 */
    if (release != NULL && jrelease != NULL) {
        (*env)->ReleaseStringUTFChars(env, jrelease, release);
    }
    if (model != NULL && jmodel != NULL) {
        (*env)->ReleaseStringUTFChars(env, jmodel, model);
    }
    if (device != NULL && jdevice != NULL) {
        (*env)->ReleaseStringUTFChars(env, jdevice, device);
    }
    if (manufacturer != NULL && jmanufacturer != NULL) {
        (*env)->ReleaseStringUTFChars(env, jmanufacturer, manufacturer);
    }
    if (cpu_abi != NULL && jcpu_abi != NULL) {
        (*env)->ReleaseStringUTFChars(env, jcpu_abi, cpu_abi);
    }
    if (cpu_abi2 != NULL && jcpu_abi2 != NULL) {
        (*env)->ReleaseStringUTFChars(env, jcpu_abi2, cpu_abi2);
    }
    if (bootloader != NULL && jbootloader != NULL) {
        (*env)->ReleaseStringUTFChars(env, jbootloader, bootloader);
    }
    if (board != NULL && jboard != NULL) {
        (*env)->ReleaseStringUTFChars(env, jboard, board);
    }
    if (version != NULL && jversion != NULL) {
        (*env)->ReleaseStringUTFChars(env, jversion, version);
    }
    if (region != NULL && jregion != NULL) {
        (*env)->ReleaseStringUTFChars(env, jregion, region);
    }
    if (version_name != NULL && jversion_name != NULL) {
        (*env)->ReleaseStringUTFChars(env, jversion_name, version_name);
    }

    /* @0x293ac0..0x293ac8 */
    return map;
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_SetKeyValue
 * Entry: 0x00292660, Size: 776 B
 *
 * Quirks preserved from original binary:
 * - Original typo "lanaguage" in case 2 log message (@0x358fd0).
 * - Cases 1, 2, 5, 8 call strdup(s) unconditionally even if GetStringUTFChars returned NULL.
 * - Overwrites tempdir, g_LanguageSetting, g_pOSVersion, g_RegionSetting without freeing
 *   any previous allocation.
 */
void Java_com_yoyogames_runner_RunnerJNILib_SetKeyValue(
    JNIEnv *env, jclass clazz, jint key, jint int_val, jstring str_val)
{
    const char *s;

    (void)clazz;
    /* @0x29267c */
    setJNIEnv(env);

    /* @0x292680..0x2926ac: jump table for keys 0..8 */
    switch (key) {
    case 0:
        /* @0x29272c..0x292764 */
        dbg_csol->vtable->output(dbg_csol, "@@@@@@@@@@@@  isTablet - %d\n", int_val);
        g_fAndroidIsTablet = (int_val != 0) ? 1 : 0;
        break;

    case 1:
        /* @0x292768..0x2927c8 */
        s = (*env)->GetStringUTFChars(env, str_val, NULL);
        dbg_csol->vtable->output(dbg_csol, "@@@@@@@@@@@@  temporary directory - %s\n", s);
        tempdir = strdup(s);
        if (s != NULL && str_val != NULL) {
            (*env)->ReleaseStringUTFChars(env, str_val, s);
        }
        break;

    case 2:
        /* @0x2927cc..0x29282c */
        s = (*env)->GetStringUTFChars(env, str_val, NULL);
        dbg_csol->vtable->output(dbg_csol, "@@@@@@@@@@@@  lanaguage - %s\n", s);
        g_LanguageSetting = strdup(s);
        if (s != NULL && str_val != NULL) {
            (*env)->ReleaseStringUTFChars(env, str_val, s);
        }
        break;

    case 3:
        /* @0x292830..0x292868 */
        dbg_csol->vtable->output(dbg_csol, "@@@@@@@@@@@@  dpiX - %d\n", int_val);
        g_DPIX = (float)int_val;
        break;

    case 4:
        /* @0x29286c..0x2928a4 */
        dbg_csol->vtable->output(dbg_csol, "@@@@@@@@@@@@  dpiY - %d\n", int_val);
        g_DPIY = (float)int_val;
        break;

    case 5:
        /* @0x2928a8..0x292920 */
        s = (*env)->GetStringUTFChars(env, str_val, NULL);
        dbg_csol->vtable->output(dbg_csol, "@@@@@@@@@@@@  os-version - %d(%s)\n", int_val, s);
        g_fOSVersionNum = (double)int_val;
        g_pOSVersion = strdup(s);
        if (s != NULL && str_val != NULL) {
            (*env)->ReleaseStringUTFChars(env, str_val, s);
        }
        break;

    case 8:
        /* @0x2926b0..0x292728 */
        s = (*env)->GetStringUTFChars(env, str_val, NULL);
        dbg_csol->vtable->output(dbg_csol, "@@@@@@@@@@@@  region - %s\n", s);
        g_RegionSetting = strdup(s);
        if (s != NULL && str_val != NULL) {
            (*env)->ReleaseStringUTFChars(env, str_val, s);
        }
        break;

    default:
        /* @0x292688, @0x2926a4, @0x2926a8 (cases 6, 7, and out-of-range) */
        break;
    }
}
