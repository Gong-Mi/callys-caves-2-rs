/*
 * Semantic C intermediate recovery of Java_com_yoyogames_runner_RunnerJNILib_Startup
 * from libyoyo_armv7.so
 * (SHA-256: 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a).
 *
 * Function (1, 5,696 B total):
 *   - Java_com_yoyogames_runner_RunnerJNILib_Startup (0x0029062c, 5,696 B)
 *     body_sha256: 2f050bf1e3210e4645b84678eb2c7115c121be418802de0eeba97bb6e3654260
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

#include <stddef.h>
#include <stdint.h>

typedef int32_t jint;
typedef uint8_t jboolean;
typedef void *jobject;
typedef void *jclass;
typedef void *jstring;
typedef void *jfieldID;
typedef void *jmethodID;
typedef uint32_t pthread_key_t;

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

/* Minimal ARM32 JNINativeInterface_ table covering slots used by Startup(). */
typedef struct JNINativeInterface_ {
    void *reserved_00[6];
    jclass (*FindClass)(const struct JNINativeInterface_ **env, const char *name);                              /* +0x18 */
    void *reserved_1c[14];
    jobject (*NewGlobalRef)(const struct JNINativeInterface_ **env, jobject obj);                               /* +0x54 */
    void *reserved_58[91];
    jmethodID (*GetStaticMethodID)(const struct JNINativeInterface_ **env, jclass clazz,
                                   const char *name, const char *sig);                                          /* +0x1c4 */
    void *reserved_1c8[30];
    jfieldID (*GetStaticFieldID)(const struct JNINativeInterface_ **env, jclass clazz,
                                 const char *name, const char *sig);                                            /* +0x240 */
    jobject (*GetStaticObjectField)(const struct JNINativeInterface_ **env, jclass clazz, jfieldID fieldID);    /* +0x244 */
    void *reserved_248[23];
    const char *(*GetStringUTFChars)(const struct JNINativeInterface_ **env, jstring str, jboolean *isCopy);    /* +0x2a4 */
    void (*ReleaseStringUTFChars)(const struct JNINativeInterface_ **env, jstring str, const char *chars);      /* +0x2a8 */
} JNINativeInterface_;

typedef const JNINativeInterface_ *JNIEnv;

/* Resolved external callees. */
extern void _Z15ImportGLLibraryv(void);                                                     /* @0x28fce4 */
extern int pthread_key_create(pthread_key_t *key, void (*destructor)(void *));              /* @0x0b6d48 (PLT) */
extern void setJNIEnv(JNIEnv *env);                                                         /* @0x290614 */
extern JNIEnv *getJNIEnv(void);                                                             /* @0x290274 */
extern jint _ZN7_JNIEnv19CallStaticIntMethodEP7_jclassP10_jmethodIDz(
    JNIEnv *env, jclass clazz, jmethodID method, ...);                                      /* @0x0f2878 */
extern void *zip_open(const char *path, int flags, int *errorp);                            /* @0x2a4de0 */
extern char *strdup(const char *s);                                                         /* @0x0b6640 (PLT) */
extern void *malloc(size_t size);                                                           /* @0x0b6544 (PLT) */
extern void _ZN13MemoryManager4InitEv(void);                                                /* @0x27c23c */
extern void _Z18ProcessCommandLinePc(char *cmd_line);                                       /* @0x2a1cf0 */
extern int32_t _Z4Initv(void);                                                              /* @0x2a2914 */
extern void _Z10BeginToEndv(void);                                                          /* @0x2a180c */
extern void *memset(void *s, int c, size_t n);                                              /* @0x0b65b0 (PLT) */
extern int32_t _Z30PackageManagerHasSystemFeaturePKc(const char *feature);                  /* @0x290288 */
extern char *_Z6struprPc(char *s);                                                          /* @0x0c4a74 */
extern int strcmp(const char *s1, const char *s2);                                          /* @0x0b6574 (PLT) */

/* Resolved external globals. */
extern DbgConsole *rel_csol;                                 /* @0x3eb708 (.data.rel.ro) */
extern DbgConsole *dbg_csol;                                 /* @0x3eb70c (.data.rel.ro) */
extern int32_t g_SleepMargin;                                /* @0x479a28 (.bss, 4 B) */
extern uint8_t g_ReStart;                                    /* @0x479a31 (.bss, 1 B) */
extern char *g_pCommandLine;                                 /* @0x542988 (.bss, 4 B) */
extern char *g_PackageInfo;                                  /* @0x544b94 (.bss, 4 B) */
extern int32_t _ZN13MemoryManager7m_TotalE;                  /* @0x756758 (.bss, 4 B) */
extern pthread_key_t g_tlsJNIKey;                            /* @0x756c04 (.bss, 4 B) */
extern jclass g_jniClass;                                    /* @0x756d44 (.bss, 4 B) */
extern uint8_t g_localInputEvents[2560];                     /* @0x756d48 (.bss, 2560 B) */
extern int32_t g_defaultFramebuffer;                         /* @0x757748 (.bss, 4 B) */
extern char *g_pSaveFileDir;                                 /* @0x757750 (.bss, 4 B) */
extern const char *g_pAPKFilename;                           /* @0x757764 (.bss, 4 B) */
extern void *g_pAPK;                                         /* @0x757768 (.bss, 4 B) */
extern int32_t g_AndroidFire;                                /* @0x7577b0 (.bss, 4 B) */
extern int32_t g_fCheckAndroidTV;                            /* @0x7577b4 (.bss, 4 B) */
extern int32_t g_AndroidActivationNum;                       /* @0x7577b8 (.bss, 4 B) */
extern uint8_t g_AndroidResume;                              /* @0x7577bc (.bss, 1 B) */

/* Cached RunnerJNILib static jmethodIDs (79 entries, 0x00756c08..0x00756d40). */
extern jmethodID g_methodHasVsyncHandler;                    /* @0x756c08 */
extern jmethodID g_methodWaitForVsync;                       /* @0x756c0c */
extern jmethodID g_methodGetUDID;                            /* @0x756c10 */
extern jmethodID g_methodPushCancelLocalNotification;        /* @0x756c14 */
extern jmethodID g_methodPushGetLocalNotification;           /* @0x756c18 */
extern jmethodID g_methodPushLocalNotification;              /* @0x756c1c */
extern jmethodID g_methodUsingGL2;                           /* @0x756c20 */
extern jmethodID g_methodSetLaunchedFromPlayer;              /* @0x756c24 */
extern jmethodID g_methodDumpUsedMemory;                     /* @0x756c28 */
extern jmethodID g_methodCloudSynchronise;                   /* @0x756c2c */
extern jmethodID g_methodCloudStringSave;                    /* @0x756c30 */
extern jmethodID g_methodShowQuestionAsync;                  /* @0x756c34 */
extern jmethodID g_methodInputStringAsync;                   /* @0x756c38 */
extern jmethodID g_methodShowMessageAsync;                   /* @0x756c3c */
extern jmethodID g_methodAnalyticsEventExt;                  /* @0x756c40 */
extern jmethodID g_methodAnalyticsEvent;                     /* @0x756c44 */
extern jmethodID g_methodPowerSaveEnable;                    /* @0x756c48 */
extern jmethodID g_methodRequestPermission;                  /* @0x756c4c */
extern jmethodID g_methodCheckPermission;                    /* @0x756c50 */
extern jmethodID g_methodIsNetworkConnected;                 /* @0x756c54 */
extern jmethodID g_methodRestrictOrientation;                /* @0x756c58 */
extern jmethodID g_methodShowLogin;                          /* @0x756c5c */
extern jmethodID g_methodShowQuestion;                       /* @0x756c60 */
extern jmethodID g_methodInputString;                        /* @0x756c64 */
extern jmethodID g_methodSetUIVisibility;                    /* @0x756c68 */
extern jmethodID g_methodShowMessage;                        /* @0x756c6c */
extern jmethodID g_methodGetDefaultFrameBuffer;              /* @0x756c70 */
extern jmethodID g_methodClearGamepads;                      /* @0x756c74 */
extern jmethodID g_methodPlayingMP3;                         /* @0x756c78 */
extern jmethodID g_methodSetMP3Volume;                       /* @0x756c7c */
extern jmethodID g_methodResumeMP3;                          /* @0x756c80 */
extern jmethodID g_methodPauseMP3;                           /* @0x756c84 */
extern jmethodID g_methodStopMP3;                            /* @0x756c88 */
extern jmethodID g_methodPlayMP3;                            /* @0x756c8c */
extern jmethodID g_methodHttpRequest;                        /* @0x756c90 */
extern jmethodID g_methodHttpPost;                           /* @0x756c94 */
extern jmethodID g_methodHttpGet;                            /* @0x756c98 */
extern jmethodID g_methodFacebookRequestPermissions;         /* @0x756c9c */
extern jmethodID g_methodFacebookCheckPermission;            /* @0x756ca0 */
extern jmethodID g_methodFacebookUserId;                     /* @0x756ca4 */
extern jmethodID g_methodFacebookAccessToken;                /* @0x756ca8 */
extern jmethodID g_methodFacebookLoginStatus;                /* @0x756cac */
extern jmethodID g_methodFacebookLogout;                     /* @0x756cb0 */
extern jmethodID g_methodFacebookInviteDialog;               /* @0x756cb4 */
extern jmethodID g_methodFacebookDialog;                     /* @0x756cb8 */
extern jmethodID g_methodFacebookGraphRequest;               /* @0x756cbc */
extern jmethodID g_methodFacebookLogin;                      /* @0x756cc0 */
extern jmethodID g_methodFacebookInit;                       /* @0x756cc4 */
extern jmethodID g_methodGetInAppPurchaseDetail;             /* @0x756cc8 */
extern jmethodID g_methodConsumeInAppPurchase;               /* @0x756ccc */
extern jmethodID g_methodAcquireInAppPurchase;               /* @0x756cd0 */
extern jmethodID g_methodRestoreInAppPurchases;              /* @0x756cd4 */
extern jmethodID g_methodEnableInAppBilling;                 /* @0x756cd8 */
extern jmethodID g_methodLeaveRating;                        /* @0x756cdc */
extern jmethodID g_methodAdsDisplayHeight;                   /* @0x756ce0 */
extern jmethodID g_methodAdsDisplayWidth;                    /* @0x756ce4 */
extern jmethodID g_methodAdsSetup;                           /* @0x756ce8 */
extern jmethodID g_methodAdsEventPreload;                    /* @0x756cec */
extern jmethodID g_methodAdsEvent;                           /* @0x756cf0 */
extern jmethodID g_methodDisableAds;                         /* @0x756cf4 */
extern jmethodID g_methodMoveAds;                            /* @0x756cf8 */
extern jmethodID g_methodEnableAds;                          /* @0x756cfc */
extern jmethodID g_methodAchievementLogout;                  /* @0x756d00 */
extern jmethodID g_methodAchievementLoginStatus;             /* @0x756d04 */
extern jmethodID g_methodAchievementLogin;                   /* @0x756d08 */
extern jmethodID g_methodAchievementGetInfo;                 /* @0x756d0c */
extern jmethodID g_methodAchievementEvent;                   /* @0x756d10 */
extern jmethodID g_methodAchievementShow;                    /* @0x756d14 */
extern jmethodID g_methodAchievementLoadPic;                 /* @0x756d18 */
extern jmethodID g_methodCallExtensionFunction;              /* @0x756d1c */
extern jmethodID g_methodLoadLeaderboard;                    /* @0x756d20 */
extern jmethodID g_methodLoadFriends;                        /* @0x756d24 */
extern jmethodID g_methodOsGetInfo;                          /* @0x756d28 */
extern jmethodID g_methodOpenLeaderboards;                   /* @0x756d2c */
extern jmethodID g_methodOpenAchievements;                   /* @0x756d30 */
extern jmethodID g_methodIncrementAchievement;               /* @0x756d34 */
extern jmethodID g_methodSendAchievement;                    /* @0x756d38 */
extern jmethodID g_methodSendHighScore;                      /* @0x756d3c */
extern jmethodID g_methodOpenURL;                            /* @0x756d40 */

/*
 * Java_com_yoyogames_runner_RunnerJNILib_Startup
 * Entry: 0x0029062c, Size: 5,696 B (0x0029062c..0x00291c6c)
 *
 * Initializes the native YoYo Games Android runner, caches RunnerJNILib's
 * global class reference and 79 static method IDs (on first entry), opens
 * the APK archive, duplicates package/save-dir strings, allocates the default
 * command line ("-game game.droid"), initializes MemoryManager, runs command
 * line processing and Init()/BeginToEnd(), queries the default framebuffer,
 * checks Android TV ("android.software.leanback") and Amazon ("MANUFACTURER"),
 * and records g_SleepMargin.
 */
void Java_com_yoyogames_runner_RunnerJNILib_Startup(
    JNIEnv *env,
    jclass clazz,
    jstring apk_path,
    jstring save_file_dir,
    jstring package_name,
    jint sleep_margin)
{
    (void)clazz;
    jboolean is_copy; /* stack slot sp+0x2f; passed uninitialized as out-param */

    /* @0x290654..0x29066c */
    dbg_csol->vtable->output(
        dbg_csol,
        "\n***************************************\n"
        "*   YoYo Games Android Runner V0.1    *\n"
        "***************************************\t \n");

    /* @0x290670..0x290684 */
    g_AndroidResume = 0;
    g_ReStart = 0;

    /* @0x290688 */
    _Z15ImportGLLibraryv();

    /* @0x29068c..0x290698: return value intentionally ignored */
    (void)pthread_key_create(&g_tlsJNIKey, NULL);

    /* @0x29069c..0x2906a0 */
    setJNIEnv(env);

    /* @0x2906a4..0x2906b8: local ref is not deleted via DeleteLocalRef */
    jclass local_runner_class = (*env)->FindClass(env, "com/yoyogames/runner/RunnerJNILib");

    /* @0x2906bc..0x2906cc: one-time initialization guarded by g_jniClass == NULL */
    if (g_jniClass == NULL) {
        /* @0x290c00..0x290c44 */
        g_jniClass = (*env)->NewGlobalRef(env, local_runner_class);

        /* @0x290c48..0x291a80: cache 79 static method IDs on RunnerJNILib */
        g_methodOpenURL = (*env)->GetStaticMethodID(env, g_jniClass,
            "OpenURL", "(Ljava/lang/String;)V");                                                /* @0x290c58 */
        g_methodSendHighScore = (*env)->GetStaticMethodID(env, g_jniClass,
            "SendHighScore", "(Ljava/lang/String;I)V");                                         /* @0x290c90 */
        g_methodSendAchievement = (*env)->GetStaticMethodID(env, g_jniClass,
            "SendAchievement", "(Ljava/lang/String;F)V");                                       /* @0x290cbc */
        g_methodIncrementAchievement = (*env)->GetStaticMethodID(env, g_jniClass,
            "IncrementAchievement", "(Ljava/lang/String;F)V");                                  /* @0x290cf0 */
        g_methodOpenAchievements = (*env)->GetStaticMethodID(env, g_jniClass,
            "OpenAchievements", "()V");                                                         /* @0x290d1c */
        g_methodOpenLeaderboards = (*env)->GetStaticMethodID(env, g_jniClass,
            "OpenLeaderboards", "()V");                                                         /* @0x290d48 */
        g_methodOsGetInfo = (*env)->GetStaticMethodID(env, g_jniClass,
            "OsGetInfo", "()I");                                                                /* @0x290d7c */
        g_methodLoadFriends = (*env)->GetStaticMethodID(env, g_jniClass,
            "AchievementLoadFriends", "()V");                                                   /* @0x290da8 */
        g_methodLoadLeaderboard = (*env)->GetStaticMethodID(env, g_jniClass,
            "AchievementLoadLeaderboard", "(Ljava/lang/String;III)V");                          /* @0x290dd8 */
        g_methodCallExtensionFunction = (*env)->GetStaticMethodID(env, g_jniClass,
            "CallExtensionFunction",
            "(Ljava/lang/String;Ljava/lang/String;I[D[Ljava/lang/Object;)Ljava/lang/Object;");  /* @0x290e08 */
        g_methodAchievementLoadPic = (*env)->GetStaticMethodID(env, g_jniClass,
            "AchievementLoadPic", "(Ljava/lang/String;)V");                                     /* @0x290e34 */
        g_methodAchievementShow = (*env)->GetStaticMethodID(env, g_jniClass,
            "AchievementShow", "(ILjava/lang/String;I)V");                                      /* @0x290e64 */
        g_methodAchievementEvent = (*env)->GetStaticMethodID(env, g_jniClass,
            "AchievementEvent", "(Ljava/lang/String;)V");                                       /* @0x290e90 */
        g_methodAchievementGetInfo = (*env)->GetStaticMethodID(env, g_jniClass,
            "AchievementGetInfo", "(Ljava/lang/String;)V");                                     /* @0x290ebc */
        g_methodAchievementLogin = (*env)->GetStaticMethodID(env, g_jniClass,
            "AchievementLogin", "()V");                                                         /* @0x290ee8 */
        g_methodAchievementLoginStatus = (*env)->GetStaticMethodID(env, g_jniClass,
            "AchievementLoginStatus", "()I");                                                   /* @0x290f14 */
        g_methodAchievementLogout = (*env)->GetStaticMethodID(env, g_jniClass,
            "AchievementLogout", "()V");                                                        /* @0x290f40 */
        g_methodEnableAds = (*env)->GetStaticMethodID(env, g_jniClass,
            "EnableAds", "(III)V");                                                             /* @0x290f6c */
        g_methodMoveAds = (*env)->GetStaticMethodID(env, g_jniClass,
            "MoveAds", "(III)V");                                                               /* @0x290fa0 */
        g_methodAdsSetup = (*env)->GetStaticMethodID(env, g_jniClass,
            "AdsSetup", "(Ljava/lang/String;)V");                                               /* @0x290fcc */
        g_methodDisableAds = (*env)->GetStaticMethodID(env, g_jniClass,
            "DisableAds", "(I)V");                                                              /* @0x291004 */
        g_methodAdsEvent = (*env)->GetStaticMethodID(env, g_jniClass,
            "AdsEvent", "(Ljava/lang/String;)V");                                               /* @0x291030 */
        g_methodAdsEventPreload = (*env)->GetStaticMethodID(env, g_jniClass,
            "AdsEventPreload", "(Ljava/lang/String;)V");                                        /* @0x29105c */
        g_methodAdsDisplayWidth = (*env)->GetStaticMethodID(env, g_jniClass,
            "AdsDisplayWidth", "(I)I");                                                         /* @0x291090 */
        g_methodAdsDisplayHeight = (*env)->GetStaticMethodID(env, g_jniClass,
            "AdsDisplayHeight", "(I)I");                                                        /* @0x2910bc */
        g_methodLeaveRating = (*env)->GetStaticMethodID(env, g_jniClass,
            "LeaveRating",
            "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)V");     /* @0x2910ec */
        g_methodEnableInAppBilling = (*env)->GetStaticMethodID(env, g_jniClass,
            "EnableInAppBilling", "([Ljava/lang/String;)V");                                    /* @0x291118 */
        g_methodRestoreInAppPurchases = (*env)->GetStaticMethodID(env, g_jniClass,
            "RestoreInAppPurchases", "()V");                                                    /* @0x291144 */
        g_methodAcquireInAppPurchase = (*env)->GetStaticMethodID(env, g_jniClass,
            "AcquireInAppPurchase", "(Ljava/lang/String;Ljava/lang/String;I)V");                /* @0x29117c */
        g_methodConsumeInAppPurchase = (*env)->GetStaticMethodID(env, g_jniClass,
            "ConsumeInAppPurchase", "(Ljava/lang/String;Ljava/lang/String;)V");                 /* @0x2911ac */
        g_methodGetInAppPurchaseDetail = (*env)->GetStaticMethodID(env, g_jniClass,
            "GetInAppPurchaseDetail", "(Ljava/lang/String;)V");                                 /* @0x2911d8 */
        g_methodFacebookInit = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookInit", "(Ljava/lang/String;)V");                                           /* @0x291204 */
        g_methodFacebookLogin = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookLogin", "([Ljava/lang/String;)V");                                         /* @0x291238 */
        g_methodFacebookAccessToken = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookAccessToken", "()Ljava/lang/String;");                                     /* @0x29126c */
        g_methodFacebookUserId = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookUserId", "()Ljava/lang/String;");                                          /* @0x291298 */
        g_methodFacebookGraphRequest = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookGraphRequest",
            "(Ljava/lang/String;Ljava/lang/String;[Ljava/lang/String;I)V");                     /* @0x2912c8 */
        g_methodFacebookDialog = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookDialog", "(Ljava/lang/String;[Ljava/lang/String;I)V");                     /* @0x2912f4 */
        g_methodFacebookInviteDialog = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookInviteDialog", "(Ljava/lang/String;[Ljava/lang/String;I)V");               /* @0x291328 */
        g_methodFacebookLogout = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookLogout", "()V");                                                           /* @0x291354 */
        g_methodFacebookLoginStatus = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookLoginStatus", "()Ljava/lang/String;");                                     /* @0x291380 */
        g_methodFacebookCheckPermission = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookCheckPermission", "(Ljava/lang/String;)Z");                                /* @0x2913b0 */
        g_methodFacebookRequestPermissions = (*env)->GetStaticMethodID(env, g_jniClass,
            "FacebookRequestPermissions", "([Ljava/lang/String;Z)I");                           /* @0x2913e0 */
        g_methodHttpGet = (*env)->GetStaticMethodID(env, g_jniClass,
            "HttpGet", "(Ljava/lang/String;I)V");                                               /* @0x29140c */
        g_methodHttpPost = (*env)->GetStaticMethodID(env, g_jniClass,
            "HttpPost", "(Ljava/lang/String;Ljava/lang/String;I)V");                            /* @0x291438 */
        g_methodHttpRequest = (*env)->GetStaticMethodID(env, g_jniClass,
            "HttpRequest", "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;[BI)V");     /* @0x291468 */
        g_methodClearGamepads = (*env)->GetStaticMethodID(env, g_jniClass,
            "ClearGamepads", "()V");                                                            /* @0x291494 */
        g_methodPlayMP3 = (*env)->GetStaticMethodID(env, g_jniClass,
            "PlayMP3", "(Ljava/lang/String;I)V");                                               /* @0x2914c0 */
        g_methodStopMP3 = (*env)->GetStaticMethodID(env, g_jniClass,
            "StopMP3", "()V");                                                                  /* @0x2914ec */
        g_methodPauseMP3 = (*env)->GetStaticMethodID(env, g_jniClass,
            "PauseMP3", "()V");                                                                 /* @0x291518 */
        g_methodResumeMP3 = (*env)->GetStaticMethodID(env, g_jniClass,
            "ResumeMP3", "()V");                                                                /* @0x291544 */
        g_methodSetMP3Volume = (*env)->GetStaticMethodID(env, g_jniClass,
            "SetMP3Volume", "(F)V");                                                            /* @0x291574 */
        g_methodPlayingMP3 = (*env)->GetStaticMethodID(env, g_jniClass,
            "PlayingMP3", "()Z");                                                               /* @0x2915ac */
        g_methodGetDefaultFrameBuffer = (*env)->GetStaticMethodID(env, g_jniClass,
            "GetDefaultFrameBuffer", "()I");                                                    /* @0x2915d8 */
        g_methodShowMessage = (*env)->GetStaticMethodID(env, g_jniClass,
            "ShowMessage", "(Ljava/lang/String;)V");                                            /* @0x291604 */
        g_methodSetUIVisibility = (*env)->GetStaticMethodID(env, g_jniClass,
            "setSystemUIVisibilityFlags", "(I)V");                                              /* @0x291630 */
        g_methodInputString = (*env)->GetStaticMethodID(env, g_jniClass,
            "InputString", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;");         /* @0x291660 */
        g_methodShowQuestion = (*env)->GetStaticMethodID(env, g_jniClass,
            "ShowQuestion", "(Ljava/lang/String;)I");                                           /* @0x29168c */
        g_methodShowMessageAsync = (*env)->GetStaticMethodID(env, g_jniClass,
            "ShowMessageAsync", "(Ljava/lang/String;I)V");                                      /* @0x2916b8 */
        g_methodInputStringAsync = (*env)->GetStaticMethodID(env, g_jniClass,
            "InputStringAsync", "(Ljava/lang/String;Ljava/lang/String;I)V");                    /* @0x2916e4 */
        g_methodShowQuestionAsync = (*env)->GetStaticMethodID(env, g_jniClass,
            "ShowQuestionAsync", "(Ljava/lang/String;I)V");                                     /* @0x291710 */
        g_methodShowLogin = (*env)->GetStaticMethodID(env, g_jniClass,
            "ShowLogin", "(Ljava/lang/String;Ljava/lang/String;I)V");                           /* @0x29173c */
        g_methodRestrictOrientation = (*env)->GetStaticMethodID(env, g_jniClass,
            "RestrictOrientation", "(ZZZZZ)V");                                                 /* @0x29176c */
        g_methodIsNetworkConnected = (*env)->GetStaticMethodID(env, g_jniClass,
            "isNetworkConnected", "()Z");                                                       /* @0x291798 */
        g_methodCheckPermission = (*env)->GetStaticMethodID(env, g_jniClass,
            "CheckPermission", "(Ljava/lang/String;)I");                                        /* @0x2917c4 */
        g_methodRequestPermission = (*env)->GetStaticMethodID(env, g_jniClass,
            "RequestPermission", "(Ljava/lang/String;)V");                                      /* @0x2917f0 */
        g_methodPowerSaveEnable = (*env)->GetStaticMethodID(env, g_jniClass,
            "powersaveEnable", "(Z)V");                                                         /* @0x291820 */
        g_methodAnalyticsEvent = (*env)->GetStaticMethodID(env, g_jniClass,
            "analyticsEvent", "(Ljava/lang/String;)V");                                         /* @0x29184c */
        g_methodAnalyticsEventExt = (*env)->GetStaticMethodID(env, g_jniClass,
            "analyticsEventExt", "(Ljava/lang/String;[Ljava/lang/String;)V");                   /* @0x29187c */
        g_methodCloudStringSave = (*env)->GetStaticMethodID(env, g_jniClass,
            "cloudStringSave", "(Ljava/lang/String;Ljava/lang/String;I)V");                     /* @0x2918a8 */
        g_methodCloudSynchronise = (*env)->GetStaticMethodID(env, g_jniClass,
            "cloudSynchronise", "(I)V");                                                        /* @0x2918d4 */
        g_methodDumpUsedMemory = (*env)->GetStaticMethodID(env, g_jniClass,
            "DumpUsedMemory", "()V");                                                           /* @0x291900 */
        g_methodSetLaunchedFromPlayer = (*env)->GetStaticMethodID(env, g_jniClass,
            "SetLaunchedFromPlayer", "(Ljava/lang/String;Z)V");                                 /* @0x291930 */
        g_methodUsingGL2 = (*env)->GetStaticMethodID(env, g_jniClass,
            "UsingGL2", "()I");                                                                 /* @0x29195c */
        g_methodPushLocalNotification = (*env)->GetStaticMethodID(env, g_jniClass,
            "PushLocalNotification",
            "(FLjava/lang/String;Ljava/lang/String;Ljava/lang/String;)V");                      /* @0x29198c */
        g_methodPushGetLocalNotification = (*env)->GetStaticMethodID(env, g_jniClass,
            "PushGetLocalNotification", "(II)I");                                               /* @0x2919bc */
        g_methodPushCancelLocalNotification = (*env)->GetStaticMethodID(env, g_jniClass,
            "PushCancelLocalNotification", "(I)I");                                             /* @0x2919e8 */
        g_methodGetUDID = (*env)->GetStaticMethodID(env, g_jniClass,
            "GetUDID", "()Ljava/lang/String;");                                                 /* @0x291a14 */
        g_methodWaitForVsync = (*env)->GetStaticMethodID(env, g_jniClass,
            "WaitForVsync", "()V");                                                             /* @0x291a40 */
        g_methodHasVsyncHandler = (*env)->GetStaticMethodID(env, g_jniClass,
            "HasVsyncHandler", "()I");                                                          /* @0x291a6c */

        /*
         * @0x291a74..0x291aec, @0x291c30..0x291c64:
         * ORIGINAL BUG: g_pAPKFilename stores the raw JNI pointer returned by
         * GetStringUTFChars WITHOUT strdup(), and ReleaseStringUTFChars() is
         * called immediately afterward, leaving g_pAPKFilename dangling.
         * Also, when zip_open() returns NULL, the function only logs an error
         * and continues startup leaving g_pAPK untouched.
         */
        const char *apk_utf = (*env)->GetStringUTFChars(env, apk_path, &is_copy);
        dbg_csol->vtable->output(dbg_csol, "Loading APK %s", apk_utf);
        g_pAPKFilename = apk_utf;
        void *apk_zip = zip_open(apk_utf, 0, NULL);
        if (apk_zip == NULL) {
            /* @0x291c4c..0x291c64 */
            dbg_csol->vtable->output(dbg_csol, "Error loading APK");
        } else {
            /* @0x291ad8..0x291ae0 */
            g_pAPK = apk_zip;
        }
        if (apk_utf != NULL && apk_path != NULL) {
            /* @0x291c30..0x291c48 */
            (*env)->ReleaseStringUTFChars(env, apk_path, apk_utf);
        }

        /* @0x291af0..0x291b28, @0x291c14..0x291c2c: package name (strdup'd, no NULL check before strdup) */
        const char *pkg_utf = (*env)->GetStringUTFChars(env, package_name, &is_copy);
        g_PackageInfo = strdup(pkg_utf);
        if (pkg_utf != NULL && package_name != NULL) {
            (*env)->ReleaseStringUTFChars(env, package_name, pkg_utf);
        }

        /* @0x291b2c..0x291b60, @0x291bf8..0x291c10: save file dir (strdup'd, no NULL check before strdup) */
        const char *save_utf = (*env)->GetStringUTFChars(env, save_file_dir, &is_copy);
        g_pSaveFileDir = strdup(save_utf);
        if (save_utf != NULL && save_file_dir != NULL) {
            (*env)->ReleaseStringUTFChars(env, save_file_dir, save_utf);
        }

        /* @0x291b64..0x291bc8: allocate 8,192 B command line and copy "-game game.droid\0" (17 B) */
        dbg_csol->vtable->output(dbg_csol, "Just before strdup\n");
        static const char kDefaultCmdLine[17] = "-game game.droid";
        char *cmd = (char *)malloc(8192);
        g_pCommandLine = cmd;
        for (size_t i = 0; i < 17; ++i) {
            cmd[i] = kDefaultCmdLine[i];
        }
        dbg_csol->vtable->output(dbg_csol, "CommandLine: %s\n", cmd);

        /* @0x291bcc..0x291bf4 */
        _ZN13MemoryManager4InitEv();
        dbg_csol->vtable->output(dbg_csol, "MemoryManager allocated: %d\n", _ZN13MemoryManager7m_TotalE);
    }

    /* @0x2906d0..0x2906e8 */
    _Z18ProcessCommandLinePc(g_pCommandLine);
    if (_Z4Initv() == 0) {
        /*
         * ORIGINAL QUIRK: when Init() returns 0, Startup() returns immediately
         * without logging "Finished Init\n", calling BeginToEnd(), clearing
         * g_localInputEvents, querying framebuffer/leanback/MANUFACTURER, or
         * storing g_SleepMargin = sleep_margin.
         */
        return; /* @0x290878..0x29087c */
    }

    /* @0x2906ec..0x290704 */
    dbg_csol->vtable->output(dbg_csol, "Finished Init\n");
    _Z10BeginToEndv();

    /* @0x290708..0x290718 */
    memset(g_localInputEvents, 0, 2560);

    /* @0x29071c..0x29075c */
    JNIEnv *jni_env = getJNIEnv();
    jint fb = _ZN7_JNIEnv19CallStaticIntMethodEP7_jclassP10_jmethodIDz(
        jni_env, g_jniClass, g_methodGetDefaultFrameBuffer);
    g_defaultFramebuffer = fb;
    dbg_csol->vtable->output(dbg_csol, "Finished BeginToEnd, default frame buffer is: %d\n", fb);

    /* @0x290760..0x2907ac */
    g_AndroidActivationNum = 0;
    int32_t has_leanback = _Z30PackageManagerHasSystemFeaturePKc("android.software.leanback");
    g_fCheckAndroidTV = has_leanback;
    rel_csol->vtable->output(rel_csol, "android.software.leanback = %d\n", has_leanback);

    /*
     * @0x2907b0..0x290868:
     * ORIGINAL BUG: manufacturer_utf is never passed to ReleaseStringUTFChars(),
     * and _Z6struprPc() mutates the JNI-owned UTF buffer in-place before comparing
     * against "AMAZON". Local refs (build_class, manufacturer_obj) are also not freed.
     */
    jclass build_class = (*env)->FindClass(env, "android/os/Build");
    jfieldID manufacturer_field = (*env)->GetStaticFieldID(
        env, build_class, "MANUFACTURER", "Ljava/lang/String;");
    jstring manufacturer_str = (jstring)(*env)->GetStaticObjectField(
        env, build_class, manufacturer_field);
    char *manufacturer_utf = (char *)(*env)->GetStringUTFChars(env, manufacturer_str, &is_copy);
    rel_csol->vtable->output(rel_csol, "MANUFACTURER = %s\n", manufacturer_utf);
    _Z6struprPc(manufacturer_utf);
    int cmp = strcmp(manufacturer_utf, "AMAZON");
    /* rsbs r0, r0, #1; movlo r0, #0 -> (cmp == 0) ? 1 : 0 */
    g_AndroidFire = (cmp == 0) ? 1 : 0;

    /* @0x29086c..0x290874 */
    g_SleepMargin = sleep_margin;
}
