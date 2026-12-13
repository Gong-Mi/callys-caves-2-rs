#include <stddef.h>

/* _Z8YYStrDupPKc @0xdb8c8: defined GLOBAL STT_FUNC, ARM, 108 bytes / 27
 * words in the pinned original image (SHA-256
 * 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a).
 * The exact body bytes hash to
 * 99699e085de0d9ab921419d501b3f8e40db163586bafd7af016826f0302e2642.
 * Original words, in address order (the last two are literal-pool data):
 *   @0xdb8c8 e92d4070 push {r4, r5, r6, lr}
 *   @0xdb8cc e1a04000 mov r4, r0
 *   @0xdb8d0 e59f0054 ldr r0, [pc, #0x54]
 *   @0xdb8d4 e08f0000 add r0, pc, r0
 *   @0xdb8d8 eb06801a bl 0x27b948 <_Z17memLogPushContextPKc>
 *   @0xdb8dc e3540000 cmp r4, #0
 *   @0xdb8e0 0a00000f beq 0xdb924
 *   @0xdb8e4 e1a00004 mov r0, r4
 *   @0xdb8e8 ebff6b12 bl 0xb6538 <strlen@plt>
 *   @0xdb8ec e3a03001 mov r3, #1
 *   @0xdb8f0 e59f1038 ldr r1, [pc, #0x38]
 *   @0xdb8f4 e3022cbd movw r2, #0x2cbd
 *   @0xdb8f8 e08f1001 add r1, pc, r1
 *   @0xdb8fc e0805003 add r5, r0, r3
 *   @0xdb900 e1a00005 mov r0, r5
 *   @0xdb904 eb06855b bl 0x27ce78 <_ZN13MemoryManager5AllocEjPKcib>
 *   @0xdb908 e1a01004 mov r1, r4
 *   @0xdb90c e1a02005 mov r2, r5
 *   @0xdb910 e1a06000 mov r6, r0
 *   @0xdb914 ebff6b28 bl 0xb65bc <memcpy@plt>
 *   @0xdb918 eb06800b bl 0x27b94c <_Z16memLogPopContextv>
 *   @0xdb91c e1a00006 mov r0, r6
 *   @0xdb920 e8bd8070 pop {r4, r5, r6, pc}
 *   @0xdb924 e1a06004 mov r6, r4
 *   @0xdb928 eafffffa b 0xdb918
 *   @0xdb92c 0025739c .word (PC-relative displacement)
 *   @0xdb930 00256e84 .word (PC-relative displacement)
 * The literals resolve from the ADD instruction PCs to "string copy" at
 * 0x332c78 and "jni/../jni/yoyo/../../../Files/Code/VM_Exec.cpp" at 0x332784.
 * The latter is MemoryManager::Alloc's file/tag argument; r2 is line 0x2cbd
 * (11453), and r3 is true. The source-level return spelling is not encoded
 * by this mangled name; char* below is a pointer-ABI candidate, not a recovered
 * original declaration. This is a static candidate only: no original or
 * candidate execution, and no behavioral-equivalence claim.
 */

extern "C" {
void memLogPushContext(const char *) __asm__("_Z17memLogPushContextPKc");
void memLogPopContext() __asm__("_Z16memLogPopContextv");
size_t yyStrlen(const char *) __asm__("strlen");
void *yyMemcpy(void *, const void *, size_t) __asm__("memcpy");
void *memoryManagerAlloc(unsigned int, const char *, int, bool)
    __asm__("_ZN13MemoryManager5AllocEjPKcib");
}

char *YYStrDup(const char *source) {
    char *copy;

    memLogPushContext("string copy"); // @0xdb8d0-0xdb8d8: unconditional context push
    if (source == nullptr) { // @0xdb8dc-0xdb8e0
        copy = const_cast<char *>(source); // @0xdb924: preserve null result
    } else {
        const size_t copySize = yyStrlen(source) + 1u; // @0xdb8e4-0xdb8fc
        copy = static_cast<char *>(memoryManagerAlloc(
            static_cast<unsigned int>(copySize),
            "jni/../jni/yoyo/../../../Files/Code/VM_Exec.cpp", 0x2cbd, true));
            // @0xdb8ec-0xdb904: strlen(source)+1, file tag, line, bool true
        (void)yyMemcpy(copy, source, copySize); // @0xdb908-0xdb914: includes source NUL
    }

    memLogPopContext(); // @0xdb918: shared cleanup on both paths
    return copy; // @0xdb91c-0xdb920; null path branches through @0xdb928
}
