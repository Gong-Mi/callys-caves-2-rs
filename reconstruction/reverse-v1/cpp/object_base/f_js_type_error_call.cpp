#include "object_internal.hpp"

class CInstance;

/* The raw GLOBAL OBJECT is 4 bytes at 0x47a134. Its source-level type and
 * producer are not established here; this view preserves the single word read.
 */
extern "C" uint32_t g_pAsyncLoadBuffers;

/* Signature follows the defined dynsym name at 0x243de0:
 * _Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_.
 * The body is deliberately not recovered in this batch. */
void NativeErrorCall(const char *, YYObjectBase *, RValue &, CInstance *,
                     CInstance *, int, RValue *);

/* _Z17F_JSTypeErrorCallR6RValueP9CInstanceS2_iPS_ @0x244134: defined GLOBAL
 * ARM STT_FUNC, 80 bytes / 20 words, body SHA-256
 * b8fc0a47587bc855add4036fb0a3c59cc763288e34dc8a3430c611533800eb4c.
 * The 18 instruction words and 2 in-body pool words are:
 * @0x244134 push {r4, r5, lr}       preserve RValue reference and arg1
 * @0x244138 sub sp, sp, #20         reserve three stack arguments + padding
 * @0x24413c ldr r12, [pc, #0x38]    load pool word at 0x24417c
 * @0x244140 mov r4, r0              preserve incoming RValue&
 * @0x244144 ldr lr, [sp, #0x20]    fetch incoming stack argument 5
 * @0x244148 mov r5, r1              preserve incoming CInstance* argument 1
 * @0x24414c ldr r12, [pc, r12]     PC+8 plus pool offset -> GOT slot 0x3ed9e4
 * @0x244150 ldr r0, [pc, #0x28]    load pool word at 0x244180
 * @0x244154 ldr r1, [r12]          load the global pointer value
 * @0x244158 add r0, pc, r0         string VA = 0x355974, bytes "TypeError\\0"
 * @0x24415c str r2, [sp]           stack NativeErrorCall argument 5
 * @0x244160 mov r2, r4              NativeErrorCall argument 3 = original RValue&
 * @0x244164 str r3, [sp, #0x4]     stack NativeErrorCall argument 6
 * @0x244168 mov r3, r5              NativeErrorCall argument 4 = original arg1
 * @0x24416c str lr, [sp, #0x8]     stack NativeErrorCall argument 7
 * @0x244170 bl 0x243de0 <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_>
 * @0x244174 add sp, sp, #20
 * @0x244178 pop {r4, r5, pc}
 * @0x24417c .word 0x001ad590        R_ARM_RELATIVE PIC/GOT offset component
 * @0x244180 .word 0x00111814        PC-relative string offset
 *
 * ELF binding: 0x24414c uses PC+8 (0x244154)+0x001ad590 = GOT slot
 * 0x3ed9e4. llvm-readelf -rW reports R_ARM_RELATIVE there; llvm-readelf -x
 * .got shows implicit addend 0x0047a134, matching defined GLOBAL OBJECT
 * g_pAsyncLoadBuffers (size 4) at 0x47a134. The next LDR reads the current
 * word stored in that global; its runtime value/type producer remain unknown.
 * The ADD at 0x244158 uses PC+8 (0x244160)+0x00111814 = 0x355974;
 * llvm-readelf -x .rodata bytes there are 54 79 70 65 45 72 72 6f 72 00
 * ("TypeError\\0").
 * Candidate return is void, matching the existing caller-side declaration;
 * original return spelling is not encoded and this wrapper's caller ignores it.
 */
void F_JSTypeErrorCall(RValue &value, CInstance *firstInstance,
                       CInstance *secondInstance, int argc, RValue *arguments) {
    const uint32_t globalWord =
        object_wire::read(object_wire::address(&g_pAsyncLoadBuffers), 0u); // @0x24413c-0x244154
    YYObjectBase *globalObject = reinterpret_cast<YYObjectBase *>(
        static_cast<uintptr_t>(globalWord));

    NativeErrorCall("TypeError", globalObject, value, firstInstance,
                    secondInstance, argc, arguments); // @0x244158-0x244170
}
