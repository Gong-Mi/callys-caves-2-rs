#include <stddef.h>

#include "object_internal.hpp"

/* Local declaration seams for the original direct dependencies. */
void *operator new(size_t);
extern "C" unsigned int strlen(const char *);
extern char *YYStrDup(const char *);

/* _Z14YYCreateStringP6RValuePKc @0xe5258: defined GLOBAL ARM STT_FUNC,
 * 116 bytes / 29 words, body SHA-256
 * 3692ee9e004305dfb639797857a650796c0d50b779968051ccb56449198d82b0.
 * The 12-byte string record is observed as {str, refcount=1, strlen}; only
 * the accessed RValue words are represented, not a complete RValue class.
 *
 * Original word/control-flow anchors:
 * @0xe5258 ldr r3, [r0, #0xc]        read the full tag word
 * @0xe525c push {r4, r5, r6, lr}     preserve value, allocation, source, LR
 * @0xe5260 sub r3, r3, #1            wrapping 32-bit subtraction
 * @0xe5264 bic r3, r3, #-16777216    clear bits 24..31
 * @0xe5268 mov r4, r0                retain RValue pointer
 * @0xe526c bic r3, r3, #3            clear bits 0..1
 * @0xe5270 mov r6, r1                retain source pointer
 * @0xe5274 cmp r3, #0                test ((tag-1)&0x00fffffc)
 * @0xe5278 bne 0xe5280               skip release only when the mask is zero
 * @0xe527c bl 0xc0a7c <_Z16FREE_RValue__PreP6RValue>
 * @0xe5280 mov r3, #0
 * @0xe5284 mov r2, #5
 * @0xe5288 str r3, [r4, #8]          clear RValue auxiliary word
 * @0xe528c mov r0, #12               allocate exactly the 12-byte record
 * @0xe5290 str r3, [r4]              clear RValue payload before publishing
 * @0xe5294 str r2, [r4, #0xc]        set temporary kind 5
 * @0xe5298 bl 0x27c524 <_Znwj>       operator new(12)
 * @0xe529c mov r5, r0                retain allocated record
 * @0xe52a0 subs r0, r6, #0           null test for strlen only
 * @0xe52a4 beq 0xe52ac               null source keeps length zero
 * @0xe52a8 bl 0xb6538 <strlen@plt>
 * @0xe52ac str r0, [r5, #8]          store length, including null-source zero
 * @0xe52b0 mov r0, r6                YYStrDup receives original source pointer
 * @0xe52b4 bl 0xdb8c8 <_Z8YYStrDupPKc>
 * @0xe52b8 mov r3, #1                record refcount
 * @0xe52bc stm r5, {r0, r3}          store {duplicated str, refcount}
 * @0xe52c0 str r3, [r4, #0xc]        publish string kind 1
 * @0xe52c4 str r5, [r4]              publish record pointer
 * @0xe52c8 pop {r4, r5, r6, pc}
 * No literal-pool words belong to this function.
 * Candidate ABI: void(RValue*, const char*); return spelling is not encoded.
 * Static-only: external providers, allocation failure/unwind, full layouts,
 * and runtime behavior are not established by this body or its compilation.
 */
void YYCreateString(RValue *value, const char *source) {
    const uint32_t valueAddress = object_wire::address(value);
    const uint32_t tagMinusOne =
        object_wire::read(valueAddress, 0x0cu) - 1u; // @0xe5258-0xe5260
    const uint32_t releaseMask = tagMinusOne & 0x00fffffcu; // @0xe5264-0xe526c

    if (releaseMask != 0u) { // @0xe5274-0xe527c
        FREE_RValue__Pre(value);
    }

    object_wire::write(valueAddress, 0x08u, 0u); // @0xe5288
    object_wire::write(valueAddress, 0x00u, 0u); // @0xe5290
    object_wire::write(valueAddress, 0x0cu, 5u); // @0xe5294

    void *record = ::operator new(12u); // @0xe528c-0xe5298
    uint32_t length = 0u;
    if (source != nullptr) { // @0xe52a0-0xe52a8
        length = strlen(source);
    }
    object_wire::write(object_wire::address(record), 0x08u, length); // @0xe52ac

    char *duplicated = YYStrDup(source); // @0xe52b0-0xe52b4; unconditional
    object_wire::write(object_wire::address(record), 0x00u,
                       object_wire::address(duplicated)); // @0xe52bc
    object_wire::write(object_wire::address(record), 0x04u, 1u); // @0xe52bc

    object_wire::write(valueAddress, 0x0cu, 1u); // @0xe52c0
    object_wire::write(valueAddress, 0x00u, object_wire::address(record)); // @0xe52c4
}
