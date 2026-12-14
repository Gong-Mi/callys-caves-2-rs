/*
 * Semantic C intermediate recovery of Batch B (12 async/callback/result
 * functions) of RunnerJNILib native JNI entry points from libyoyo_armv7.so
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
 * Original quirks and bugs are preserved faithfully and documented inline.
 */

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct JNINativeInterface JNINativeInterface;
typedef const JNINativeInterface *JNIEnv;
typedef void *jclass;
typedef void *jstring;
typedef void *jarray;
typedef void *jbyteArray;
typedef int32_t jint;
typedef int32_t jsize;
typedef int8_t jbyte;
typedef uint8_t jboolean;

/* Minimal JNINativeInterface subset matching ARM32 NDK vtable offsets. */
struct JNINativeInterface {
    void *pad_000[169];
    const char *(*GetStringUTFChars)(JNIEnv *env, jstring str, jboolean *isCopy);                     /* +0x2a4 */
    void (*ReleaseStringUTFChars)(JNIEnv *env, jstring str, const char *utf);                         /* +0x2a8 */
    jsize (*GetArrayLength)(JNIEnv *env, jarray array);                                               /* +0x2ac */
    void *pad_2b0[12];
    jbyte *(*GetByteArrayElements)(JNIEnv *env, jbyteArray array, jboolean *isCopy);                  /* +0x2e0 */
    void *pad_2e4[7];
    void (*ReleaseByteArrayElements)(JNIEnv *env, jbyteArray array, jbyte *elems, jint mode);         /* +0x300 */
    void *pad_304[7];
    void (*GetByteArrayRegion)(JNIEnv *env, jbyteArray array, jsize start, jsize len, jbyte *buf);    /* +0x320 */
};

/* Minimal vtable prefix for dbg_csol / rel_csol (slot +0x0c is printf-style output). */
typedef struct DbgConsoleVtable {
    void *slot_00;
    void *slot_04;
    void *slot_08;
    void (*output)(void *self, const char *fmt, ...); /* +0x0c */
} DbgConsoleVtable;

typedef struct DbgConsole {
    const DbgConsoleVtable *vtable;
} DbgConsole;

/* 68-byte HTTP_REQ_CONTEXT layout (only fields touched by Batch B). */
typedef struct HTTP_REQ_CONTEXT HTTP_REQ_CONTEXT;
struct HTTP_REQ_CONTEXT {
    uint32_t field_00;        /* +0x00 */
    HTTP_REQ_CONTEXT *next;   /* +0x04 */
    uint32_t field_08;        /* +0x08 */
    int32_t state;            /* +0x0c: 3 = in progress, 7 = complete */
    uint32_t field_10[4];     /* +0x10..+0x1f */
    char *final_url;          /* +0x20 */
    int32_t id;               /* +0x24 */
    int32_t status;           /* +0x28 */
    uint32_t field_2c[2];     /* +0x2c..+0x33 */
    void *buf;                /* +0x34 */
    int32_t buf_capacity;     /* +0x38 */
    int32_t data_len;         /* +0x3c */
    int32_t content_length;   /* +0x40 */
};

typedef int32_t (*HttpPostBack)(HTTP_REQ_CONTEXT *ctx, void *arg, int32_t *out);
typedef void (*HttpCleanupFn)(HTTP_REQ_CONTEXT *ctx);

/* 8-byte user data allocated by LoadPicForUserWithUrl (GameMakerM.cpp:2558). */
typedef struct AchievementPicInfo {
    char *user_id;            /* +0x00 */
    int32_t sprite_index;     /* +0x04 */
} AchievementPicInfo;

/* 8-byte user data allocated by onItemPurchase (GameMakerM.cpp:2205). */
typedef struct PurchaseInfo {
    int32_t status;           /* +0x00 */
    char *item_id;            /* +0x04 */
} PurchaseInfo;

/* Minimal 16-byte RValue layout used by callreward. */
typedef struct RValue {
    union {
        double val;           /* +0x00: VALUE_REAL payload */
        void *ptr;
    } u;
    uint32_t flags;           /* +0x08 */
    int32_t kind;             /* +0x0c: 0 = VALUE_REAL */
} RValue;

typedef struct DynamicArrayOfRValue {
    int32_t length;           /* +0x00 */
    RValue *data;             /* +0x04 */
} DynamicArrayOfRValue;

typedef struct CInstance CInstance;

/* Resolved external callees. */
extern void setJNIEnv(JNIEnv *env);                                                               /* @0x290614 */
extern JNIEnv *getJNIEnv(void);                                                                   /* @0x290274 */
extern void _ZN16HTTP_REQ_CONTEXT18SetResponseHeadersEPc(HTTP_REQ_CONTEXT *self, char *headers);  /* @0x18e2d4 */
extern void _ZN16HTTP_REQ_CONTEXTC2EPKciPFiPS_PvPiEPFvS2_ES3_b(
    HTTP_REQ_CONTEXT *self, const char *url, int32_t type, HttpPostBack postback,
    HttpCleanupFn cleanup, void *user_data, bool flag);                                           /* @0x18d834 */
extern void _ZN13MemoryManager4FreeEPKv(const void *ptr);                                         /* @0x27c2d0 */
extern void *_ZN13MemoryManager5AllocEjPKcib(
    uint32_t size, const char *file, int32_t line, bool zero);                                    /* @0x27ce78 */
extern void *_Znwj(uint32_t size);                                                                /* @0x27c524 */
extern char *_Z8YYStrDupPKc(const char *s);                                                       /* @0x0db8c8 */
extern void _ZN10InputQuery9SetResultEiiPKc(int32_t id, int32_t status, const char *result);      /* @0x0f274c */
extern void _ZN10InputQuery19SetUserNamePasswordEiiPKc(
    int32_t id, int32_t pass_len, const char *username);                                          /* @0x0f27b4 */
extern int32_t _Z10Sprite_AddPKcibbbbii(
    const char *fname, int32_t imgnumb, bool removeback, bool smooth,
    bool xorig_flag, bool yorig_flag, int32_t xorig, int32_t yorig);                              /* @0x1f114c */
extern void _Z14Push_SendEventb14ePushEventTypePKc(
    bool local, int32_t event_type, const char *data);                                            /* @0x155f84 */
extern void _Z11YYSetStringP6RValuePKc(RValue *val, const char *str);                             /* @0x0dc308 */
extern void _Z14Script_PerformiP9CInstanceS0_iP6RValueP20DynamicArrayOfRValue(
    int32_t script_id, CInstance *self, CInstance *other,
    int32_t argc, RValue *res, DynamicArrayOfRValue *args);                                       /* @0x1e0774 */
extern void _Z17Error_Show_ActionPKcb(const char *msg, bool abort);                               /* @0x0ecf70 */
extern int32_t _Z10PB_OurInfoP16HTTP_REQ_CONTEXTPvPi(
    HTTP_REQ_CONTEXT *ctx, void *arg, int32_t *out);                                              /* @0x28fa58 */
extern int32_t _Z23PB_AchievementPicLoadedP16HTTP_REQ_CONTEXTPvPi(
    HTTP_REQ_CONTEXT *ctx, void *arg, int32_t *out);                                              /* @0x28fb88 */
extern int32_t _Z15PB_PurchaseInfoP16HTTP_REQ_CONTEXTPvPi(
    HTTP_REQ_CONTEXT *ctx, void *arg, int32_t *out);                                              /* @0x28faf4 */

/* Resolved external libc / PLT callees. */
extern void free(void *ptr);                                                                      /* @0x0b655c (PLT) */
extern void *memcpy(void *dst, const void *src, size_t n);                                        /* @0x0b65bc (PLT) */
extern char *strcpy(char *dst, const char *src);                                                  /* @0x0b65a4 (PLT) */
extern char *strdup(const char *s);                                                               /* @0x0b6640 (PLT) */
extern size_t strlen(const char *s);                                                              /* @0x0b6538 (PLT) */

/* Resolved external globals. */
extern DbgConsole *rel_csol;                                                                      /* @0x3eb708 (.data.rel.ro) */
extern DbgConsole *dbg_csol;                                                                      /* @0x3eb70c (.data.rel.ro) */
extern HTTP_REQ_CONTEXT *g_pHttpHead;                                                             /* @0x5356b0 (.bss) */
extern char *g_pLoggedInName;                                                                     /* @0x757790 (.bss) */
extern char *g_pLoggedInId;                                                                       /* @0x75778c (.bss) */
extern char *g_pLoggedInStatus;                                                                   /* @0x757788 (.bss) */
extern char *g_pLoggedInType;                                                                     /* @0x757784 (.bss) */
extern char *g_pLoggedInTimeStamp;                                                                /* @0x757780 (.bss) */
extern char *g_pLoggedInToken;                                                                    /* @0x75777c (.bss) */
extern char *g_pLoggedInSign;                                                                     /* @0x757770 (.bss) */
extern uint8_t Code_Error_Occured;                                                                /* @0x47f3c4 (.bss) */
extern const char *const *Code_Error_String;                                                      /* @0x47f3c0 (.bss) */

/*
 * Java_com_yoyogames_runner_RunnerJNILib_HttpResult
 * Entry: 0x00292d08, Size: 596 B
 *
 * Original quirks:
 *   - ctx->data_len (+0x3c) is only updated when len > 0.
 *   - SetResponseHeaders() is called unconditionally even if headers_str == NULL.
 *   - Only reallocates when len > ctx->buf_capacity (not len >= ctx->buf_capacity).
 */
void Java_com_yoyogames_runner_RunnerJNILib_HttpResult(
    JNIEnv *env, jclass clazz,
    jbyteArray bytes, jint status, jint id, jstring final_url, jstring headers)
{
    (void)clazz;
    /* @0x292d20 */
    setJNIEnv(env);
    /* @0x292d24..0x292d44 */
    rel_csol->vtable->output(rel_csol, "HttpResult");

    /* @0x292d48..0x292d68 */
    int32_t len = 0;
    if (bytes != NULL) {
        len = (*env)->GetArrayLength(env, bytes);
    }

    /* @0x292d6c..0x292d90, 0x292f04..0x292f08 */
    const char *final_url_str = NULL;
    if (final_url != NULL) {
        final_url_str = (*env)->GetStringUTFChars(env, final_url, NULL);
    }

    /* @0x292d94..0x292dc4, 0x292ef4..0x292f00 */
    const char *headers_str = NULL;
    int32_t has_headers = 0;
    if (headers != NULL) {
        headers_str = (*env)->GetStringUTFChars(env, headers, NULL);
        has_headers = (headers_str != NULL) ? 1 : 0;
    }

    /* @0x292dc8..0x292e00 */
    HTTP_REQ_CONTEXT *ctx = g_pHttpHead;
    while (ctx != NULL) {
        if (ctx->id == id) {
            /* @0x292e58..0x292e60, 0x292f0c..0x292f44 */
            if (len > ctx->buf_capacity) {
                int32_t new_cap = len + 1;
                _ZN13MemoryManager4FreeEPKv(ctx->buf);
                ctx->buf = _ZN13MemoryManager5AllocEjPKcib(
                    (uint32_t)new_cap,
                    "jni/../jni/yoyo/../../../Platform/MemoryManager.h", 70, true);
                ctx->buf_capacity = new_cap;
            }
            /* @0x292e64..0x292e80 */
            _ZN16HTTP_REQ_CONTEXT18SetResponseHeadersEPc(ctx, (char *)headers_str);
            ctx->status = status;
            ctx->state = 7;
            /* @0x292e84..0x292ec8 */
            if (len > 0) {
                (*env)->GetByteArrayRegion(env, bytes, 0, len, (jbyte *)ctx->buf);
                rel_csol->vtable->output(rel_csol, "done memcopy %d  pBytes \n", len);
                ctx->data_len = len;
            }
            /* @0x292ecc..0x292ef0 */
            if (final_url_str != NULL) {
                _ZN13MemoryManager4FreeEPKv(ctx->final_url);
                ctx->final_url = NULL;
                ctx->final_url = _Z8YYStrDupPKc(final_url_str);
            }
            break;
        }
        ctx = ctx->next;
    }

    /* @0x292e04..0x292e28 */
    if (final_url_str != NULL && final_url != NULL) {
        (*env)->ReleaseStringUTFChars(env, final_url, final_url_str);
    }
    /* @0x292e2c..0x292e4c */
    if (has_headers != 0) {
        (*env)->ReleaseStringUTFChars(env, headers, headers_str);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_HttpProgress
 * Entry: 0x00292f84, Size: 496 B
 *
 * Original quirks:
 *   - Logs length mismatch (array_len != len) but still uses caller-supplied len.
 *   - When buf_capacity < content_length, resizes to content_length even if
 *     (ctx->data_len + len) > content_length.
 *   - Calls GetByteArrayRegion unconditionally even when bytes == NULL (with len == 0).
 *   - Fifth stack argument (status_unused at [sp, #0x38]) is ignored.
 */
void Java_com_yoyogames_runner_RunnerJNILib_HttpProgress(
    JNIEnv *env, jclass clazz,
    jbyteArray bytes, jint len, jint id, jstring final_url,
    jint status_unused, jint content_length)
{
    (void)clazz;
    (void)status_unused;
    /* @0x292fa0 */
    setJNIEnv(env);

    /* @0x292fa4..0x292ff0 */
    if (bytes == NULL) {
        len = 0;
    } else {
        jsize array_len = (*env)->GetArrayLength(env, bytes);
        if (len != array_len) {
            rel_csol->vtable->output(
                rel_csol,
                "HttpProgress length mismatch length %d _len %d",
                array_len, len);
        }
    }

    /* @0x292ff4..0x293018 */
    const char *final_url_str = NULL;
    if (final_url != NULL) {
        final_url_str = (*env)->GetStringUTFChars(env, final_url, NULL);
    }

    /* @0x29301c..0x293054 */
    HTTP_REQ_CONTEXT *ctx = g_pHttpHead;
    while (ctx != NULL) {
        if (ctx->id == id) {
            /* @0x29308c..0x2930e8 */
            int32_t new_end = ctx->data_len + len;
            if (new_end > ctx->buf_capacity) {
                int32_t new_cap = (ctx->buf_capacity < content_length)
                    ? content_length
                    : (new_end + 65536);
                void *old_buf = ctx->buf;
                ctx->buf = _ZN13MemoryManager5AllocEjPKcib(
                    (uint32_t)new_cap,
                    "jni/../jni/yoyo/../../../Platform/MemoryManager.h", 70, true);
                memcpy(ctx->buf, old_buf, (size_t)ctx->data_len);
                _ZN13MemoryManager4FreeEPKv(old_buf);
                ctx->buf_capacity = new_cap;
            }
            /* @0x2930ec..0x293130 */
            ctx->state = 3;
            ctx->content_length = content_length;
            (*env)->GetByteArrayRegion(
                env, bytes, 0, len, (jbyte *)((uint8_t *)ctx->buf + ctx->data_len));
            ctx->data_len += len;
            /* @0x293134..0x293158 */
            if (final_url_str != NULL) {
                _ZN13MemoryManager4FreeEPKv(ctx->final_url);
                ctx->final_url = NULL;
                ctx->final_url = _Z8YYStrDupPKc(final_url_str);
            }
            break;
        }
        ctx = ctx->next;
    }

    /* @0x293058..0x293080, 0x293150..0x293160 */
    if (final_url_str != NULL && final_url != NULL) {
        (*env)->ReleaseStringUTFChars(env, final_url, final_url_str);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_HttpResultString
 * Entry: 0x00293174, Size: 260 B
 *
 * Original quirks:
 *   - No NULL check on result before GetStringUTFChars, or on str before logging/strcpy.
 *   - Unbounded strcpy(ctx->buf, str) with no buf_capacity check or reallocation.
 *   - Logs via dbg_csol rather than rel_csol.
 */
void Java_com_yoyogames_runner_RunnerJNILib_HttpResultString(
    JNIEnv *env, jclass clazz, jstring result, jint status, jint id)
{
    (void)clazz;
    /* @0x29318c */
    setJNIEnv(env);
    /* @0x293190..0x2931a4 */
    const char *str = (*env)->GetStringUTFChars(env, result, NULL);
    /* @0x2931a8..0x2931d4 */
    dbg_csol->vtable->output(dbg_csol, "HttpResultString( \"%s\", %d, %d )\n", str, status, id);

    /* @0x2931d8..0x293210 */
    HTTP_REQ_CONTEXT *ctx = g_pHttpHead;
    while (ctx != NULL) {
        if (ctx->id == id) {
            /* @0x293240..0x293268 */
            ctx->state = 7;
            ctx->status = status;
            strcpy((char *)ctx->buf, str);
            ctx->data_len = (int32_t)strlen((const char *)ctx->buf) + 1;
            break;
        }
        ctx = ctx->next;
    }

    /* @0x293214..0x293234 */
    if (str != NULL && result != NULL) {
        (*env)->ReleaseStringUTFChars(env, result, str);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_CloudResultData
 * Entry: 0x002941a4, Size: 316 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_CloudResultData(
    JNIEnv *env, jclass clazz, jbyteArray data, jint status, jint id)
{
    (void)clazz;
    /* @0x2941b8 */
    setJNIEnv(env);

    /* @0x2941bc..0x2941f4, 0x29429c..0x2942a4 */
    int32_t len = 0;
    jbyte *elems = NULL;
    if (data != NULL) {
        len = (*env)->GetArrayLength(env, data);
        elems = (*env)->GetByteArrayElements(env, data, NULL);
    }

    /* @0x2941f8..0x294230 */
    HTTP_REQ_CONTEXT *ctx = g_pHttpHead;
    while (ctx != NULL) {
        if (ctx->id == id) {
            /* @0x29425c..0x294264, 0x2942a8..0x2942d4 */
            if (len > ctx->buf_capacity) {
                int32_t new_cap = len + 1;
                _ZN13MemoryManager4FreeEPKv(ctx->buf);
                ctx->buf = _ZN13MemoryManager5AllocEjPKcib(
                    (uint32_t)new_cap,
                    "jni/../jni/yoyo/../../../Platform/MemoryManager.h", 70, true);
                ctx->buf_capacity = new_cap;
            }
            /* @0x294268..0x294290 */
            ctx->status = status;
            ctx->state = 7;
            if (len > 0) {
                memcpy(ctx->buf, elems, (size_t)len);
            }
            ctx->data_len = len;
            break;
        }
        ctx = ctx->next;
    }

    /* @0x294234..0x294258, 0x29428c..0x294298 */
    if (data != NULL) {
        (*env)->ReleaseByteArrayElements(env, data, elems, 0);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_CloudResultString
 * Entry: 0x002942e0, Size: 268 B
 *
 * Original quirks:
 *   - No NULL check on str before strlen(str).
 *   - Off-by-one capacity check: reallocates only when (int32_t)len > ctx->buf_capacity,
 *     so when len == ctx->buf_capacity, strcpy writes the trailing NUL 1 byte past buf.
 */
void Java_com_yoyogames_runner_RunnerJNILib_CloudResultString(
    JNIEnv *env, jclass clazz, jstring result, jint status, jint id)
{
    (void)clazz;
    /* @0x2942f4 */
    setJNIEnv(env);
    /* @0x2942f8..0x294314 */
    const char *str = (*env)->GetStringUTFChars(env, result, NULL);
    int32_t len = (int32_t)strlen(str);

    /* @0x294318..0x294350 */
    HTTP_REQ_CONTEXT *ctx = g_pHttpHead;
    while (ctx != NULL) {
        if (ctx->id == id) {
            /* @0x29437c..0x294384, 0x2943b4..0x2943e0 */
            if (len > ctx->buf_capacity) {
                int32_t new_cap = len + 1;
                _ZN13MemoryManager4FreeEPKv(ctx->buf);
                ctx->buf = _ZN13MemoryManager5AllocEjPKcib(
                    (uint32_t)new_cap,
                    "jni/../jni/yoyo/../../../Platform/MemoryManager.h", 70, true);
                ctx->buf_capacity = new_cap;
            }
            /* @0x294388..0x2943b0 */
            ctx->state = 7;
            ctx->status = status;
            strcpy((char *)ctx->buf, str);
            ctx->data_len = (int32_t)strlen((const char *)ctx->buf) + 1;
            break;
        }
        ctx = ctx->next;
    }

    /* @0x294354..0x294374 */
    if (str != NULL && result != NULL) {
        (*env)->ReleaseStringUTFChars(env, result, str);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_InputResult
 * Entry: 0x00292c58, Size: 176 B
 *
 * Original quirk:
 *   - No NULL check on str before logging or strdup(str).
 */
void Java_com_yoyogames_runner_RunnerJNILib_InputResult(
    JNIEnv *env, jclass clazz, jstring result, jint status, jint id)
{
    (void)clazz;
    /* @0x292c70 */
    setJNIEnv(env);
    /* @0x292c74..0x292c88 */
    const char *str = (*env)->GetStringUTFChars(env, result, NULL);
    /* @0x292c8c..0x292cb8 */
    dbg_csol->vtable->output(dbg_csol, "InputResult( \"%s\", %d, %d )\n", str, status, id);
    /* @0x292cbc..0x292cd0 */
    _ZN10InputQuery9SetResultEiiPKc(id, status, strdup(str));
    /* @0x292cd4..0x292cf4 */
    if (str != NULL && result != NULL) {
        (*env)->ReleaseStringUTFChars(env, result, str);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_LoginResult
 * Entry: 0x002949f4, Size: 204 B
 *
 * Original quirk:
 *   - Passes (id, (int32_t)strlen(pass_str), strdup(user_str)) to
 *     InputQuery::SetUserNamePassword; password text itself is not duplicated or forwarded.
 */
void Java_com_yoyogames_runner_RunnerJNILib_LoginResult(
    JNIEnv *env, jclass clazz, jstring username, jstring password, jint id)
{
    (void)clazz;
    /* @0x294a04 */
    setJNIEnv(env);
    /* @0x294a08..0x294a38 */
    const char *user_str = (*env)->GetStringUTFChars(env, username, NULL);
    const char *pass_str = (*env)->GetStringUTFChars(env, password, NULL);

    /* @0x294a3c..0x294a54, 0x294a9c..0x294abc */
    if (user_str != NULL && pass_str != NULL) {
        int32_t pass_len = (int32_t)strlen(pass_str);
        char *user_dup = strdup(user_str);
        _ZN10InputQuery19SetUserNamePasswordEiiPKc(id, pass_len, user_dup);
    }

    /* @0x294a58..0x294a74 */
    if (user_str != NULL) {
        (*env)->ReleaseStringUTFChars(env, username, user_str);
    }
    /* @0x294a78..0x294a94 */
    if (pass_str != NULL) {
        (*env)->ReleaseStringUTFChars(env, password, pass_str);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_OnLoginSuccess
 * Entry: 0x00293374, Size: 1028 B
 *
 * Original quirk:
 *   - Calls strdup() on all 7 extracted UTF strings with no NULL checks.
 */
void Java_com_yoyogames_runner_RunnerJNILib_OnLoginSuccess(
    JNIEnv *env, jclass clazz,
    jstring name, jstring id, jstring status, jstring type,
    jstring timestamp, jstring token, jstring sign)
{
    (void)clazz;
    /* @0x29338c */
    setJNIEnv(env);

    /* @0x293390..0x293460 */
    const char *name_str = (*env)->GetStringUTFChars(env, name, NULL);
    const char *id_str = (*env)->GetStringUTFChars(env, id, NULL);
    const char *status_str = (*env)->GetStringUTFChars(env, status, NULL);
    const char *type_str = (*env)->GetStringUTFChars(env, type, NULL);
    const char *timestamp_str = (*env)->GetStringUTFChars(env, timestamp, NULL);
    const char *token_str = (*env)->GetStringUTFChars(env, token, NULL);
    const char *sign_str = (*env)->GetStringUTFChars(env, sign, NULL);

    /* @0x293454..0x29356c */
    if (g_pLoggedInName != NULL) {
        free(g_pLoggedInName);
        g_pLoggedInName = NULL;
    }
    if (g_pLoggedInId != NULL) {
        free(g_pLoggedInId);
        g_pLoggedInId = NULL;
    }
    if (g_pLoggedInStatus != NULL) {
        free(g_pLoggedInStatus);
        g_pLoggedInStatus = NULL;
    }
    if (g_pLoggedInType != NULL) {
        free(g_pLoggedInType);
        g_pLoggedInType = NULL;
    }
    if (g_pLoggedInTimeStamp != NULL) {
        free(g_pLoggedInTimeStamp);
        g_pLoggedInTimeStamp = NULL;
    }
    if (g_pLoggedInToken != NULL) {
        free(g_pLoggedInToken);
        g_pLoggedInToken = NULL;
    }
    if (g_pLoggedInSign != NULL) {
        free(g_pLoggedInSign);
        g_pLoggedInSign = NULL;
    }

    /* @0x293570..0x2935ec */
    g_pLoggedInName = strdup(name_str);
    g_pLoggedInId = strdup(id_str);
    g_pLoggedInStatus = strdup(status_str);
    g_pLoggedInType = strdup(type_str);
    g_pLoggedInTimeStamp = strdup(timestamp_str);
    g_pLoggedInToken = strdup(token_str);
    g_pLoggedInSign = strdup(sign_str);

    /* @0x2935d8..0x293668, 0x2936ac..0x293750 */
    if (name_str != NULL && name != NULL) {
        (*env)->ReleaseStringUTFChars(env, name, name_str);
    }
    if (id_str != NULL && id != NULL) {
        (*env)->ReleaseStringUTFChars(env, id, id_str);
    }
    if (status_str != NULL && status != NULL) {
        (*env)->ReleaseStringUTFChars(env, status, status_str);
    }
    if (type_str != NULL && type != NULL) {
        (*env)->ReleaseStringUTFChars(env, type, type_str);
    }
    if (timestamp_str != NULL && timestamp != NULL) {
        (*env)->ReleaseStringUTFChars(env, timestamp, timestamp_str);
    }
    if (token_str != NULL && token != NULL) {
        (*env)->ReleaseStringUTFChars(env, token, token_str);
    }
    if (sign_str != NULL && sign != NULL) {
        (*env)->ReleaseStringUTFChars(env, sign, sign_str);
    }

    /* @0x29366c..0x2936a0 */
    HTTP_REQ_CONTEXT *ctx = (HTTP_REQ_CONTEXT *)_Znwj(68);
    _ZN16HTTP_REQ_CONTEXTC2EPKciPFiPS_PvPiEPFvS2_ES3_b(
        ctx, NULL, 0, _Z10PB_OurInfoP16HTTP_REQ_CONTEXTPvPi, NULL, NULL, false);
    ctx->state = 7;
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_LoadPicForUserWithUrl
 * Entry: 0x0029401c, Size: 392 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_LoadPicForUserWithUrl(
    JNIEnv *env, jclass clazz, jstring user_id, jstring url)
{
    (void)clazz;
    /* @0x294030 */
    setJNIEnv(env);
    /* @0x294034..0x294064 */
    const char *user_id_str = (*env)->GetStringUTFChars(env, user_id, NULL);
    const char *url_str = (*env)->GetStringUTFChars(env, url, NULL);

    /* @0x294068..0x294094 */
    rel_csol->vtable->output(
        rel_csol,
        "LoadPicForUserWithUrl called for %s with url %s\n",
        user_id_str, url_str);

    /* @0x294098..0x2940bc */
    int32_t sprite_index = _Z10Sprite_AddPKcibbbbii(
        url_str, 0, false, false, false, false, 0, 0);

    /* @0x2940c0..0x2940dc */
    rel_csol->vtable->output(
        rel_csol,
        "LoadPicForUserWithUrl post Sprite_Add call sprite index returned %d\n",
        sprite_index);

    /* @0x2940e0..0x29410c */
    AchievementPicInfo *info = (AchievementPicInfo *)_ZN13MemoryManager5AllocEjPKcib(
        sizeof(AchievementPicInfo),
        "jni/../jni/yoyo/../../../Android/GameMakerM.cpp", 2558, true);
    info->user_id = _Z8YYStrDupPKc(user_id_str);
    info->sprite_index = sprite_index;

    /* @0x294104..0x294134, 0x294174..0x29418c */
    if (user_id_str != NULL && user_id != NULL) {
        (*env)->ReleaseStringUTFChars(env, user_id, user_id_str);
    }
    if (url_str != NULL && url != NULL) {
        (*env)->ReleaseStringUTFChars(env, url, url_str);
    }

    /* @0x294138..0x294168 */
    HTTP_REQ_CONTEXT *ctx = (HTTP_REQ_CONTEXT *)_Znwj(68);
    _ZN16HTTP_REQ_CONTEXTC2EPKciPFiPS_PvPiEPFvS2_ES3_b(
        ctx, NULL, 0, _Z23PB_AchievementPicLoadedP16HTTP_REQ_CONTEXTPvPi, NULL, info, false);
    ctx->state = 7;
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_GCMPushResult
 * Entry: 0x00294c4c, Size: 112 B
 */
void Java_com_yoyogames_runner_RunnerJNILib_GCMPushResult(
    JNIEnv *env, jclass clazz, jstring data, jint event_type, jboolean local)
{
    (void)clazz;
    /* @0x294c60 */
    setJNIEnv(env);
    /* @0x294c64..0x294c78 */
    const char *data_str = (*env)->GetStringUTFChars(env, data, NULL);
    /* @0x294c7c..0x294c90 */
    _Z14Push_SendEventb14ePushEventTypePKc(local != 0, event_type, data_str);
    /* @0x294c94..0x294cb4 */
    if (data_str != NULL && data != NULL) {
        (*env)->ReleaseStringUTFChars(env, data, data_str);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_callreward
 * Entry: 0x002943ec, Size: 300 B
 *
 * Original quirk:
 *   - Uses getJNIEnv() for GetStringUTFChars, but uses the saved env parameter
 *     for ReleaseStringUTFChars.
 */
void Java_com_yoyogames_runner_RunnerJNILib_callreward(
    JNIEnv *env, jclass clazz, jint script_id, jint amount, jstring currency)
{
    (void)clazz;
    /* @0x29441c */
    setJNIEnv(env);

    /* @0x294420..0x29444c */
    RValue args[2];
    DynamicArrayOfRValue arr;
    RValue res;
    arr.length = 2;
    arr.data = args;
    args[0].kind = 0; /* VALUE_REAL */
    args[0].u.val = (double)amount;

    /* @0x294450..0x294474 */
    JNIEnv *cur_env = getJNIEnv();
    const char *currency_str = (*cur_env)->GetStringUTFChars(cur_env, currency, NULL);
    _Z11YYSetStringP6RValuePKc(&args[1], currency_str);

    /* @0x294478..0x294480, 0x2944ec..0x294504 */
    if (currency_str != NULL && currency != NULL) {
        (*env)->ReleaseStringUTFChars(env, currency, currency_str);
    }

    /* @0x294484..0x2944a4 */
    _Z14Script_PerformiP9CInstanceS0_iP6RValueP20DynamicArrayOfRValue(
        script_id, NULL, NULL, 2, &res, &arr);

    /* @0x2944a8..0x2944d0 */
    if (Code_Error_Occured != 0) {
        _Z17Error_Show_ActionPKcb(*Code_Error_String, false);
    }
}

/*
 * Java_com_yoyogames_runner_RunnerJNILib_onItemPurchase
 * Entry: 0x00293278, Size: 252 B
 *
 * Original quirk:
 *   - Logs the PurchaseInfo* pointer itself with "%d" instead of status.
 */
void Java_com_yoyogames_runner_RunnerJNILib_onItemPurchase(
    JNIEnv *env, jclass clazz, jstring item_id, jint status)
{
    (void)clazz;
    /* @0x29328c */
    setJNIEnv(env);
    /* @0x293290..0x2932a4 */
    const char *item_id_str = (*env)->GetStringUTFChars(env, item_id, NULL);

    /* @0x2932a8..0x2932ec */
    PurchaseInfo *info = (PurchaseInfo *)_ZN13MemoryManager5AllocEjPKcib(
        sizeof(PurchaseInfo),
        "jni/../jni/yoyo/../../../Android/GameMakerM.cpp", 2205, true);
    info->status = status;
    info->item_id = _Z8YYStrDupPKc(item_id_str);

    /* @0x2932d4..0x2932fc: prints pointer `info` with %d (original quirk) */
    rel_csol->vtable->output(
        rel_csol,
        "Setting purchase info itemid to %s for %d\n",
        info->item_id, (int32_t)(intptr_t)info);

    /* @0x293300..0x29333c */
    HTTP_REQ_CONTEXT *ctx = (HTTP_REQ_CONTEXT *)_Znwj(68);
    _ZN16HTTP_REQ_CONTEXTC2EPKciPFiPS_PvPiEPFvS2_ES3_b(
        ctx, NULL, 0, _Z15PB_PurchaseInfoP16HTTP_REQ_CONTEXTPvPi, NULL, info, false);
    ctx->state = 7;

    /* @0x293330..0x293358 */
    if (item_id_str != NULL && item_id != NULL) {
        (*env)->ReleaseStringUTFChars(env, item_id, item_id_str);
    }
}
