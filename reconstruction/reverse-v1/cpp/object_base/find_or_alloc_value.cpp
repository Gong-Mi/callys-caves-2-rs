#include "../vm_exec/vm_exec.hpp"
#include "../scripting/script_runtime.hpp"

/* _ZN12YYObjectBase16FindOrAllocValueEPKc @0x196bc4: defined global ARM
 * STT_FUNC in the pinned original image, 48 bytes / 12 words, body SHA-256
 * e574ad27db74288ba5ff844adfb4c65e5c6ed9c1c61572d1c357be47cee219cf.
 * The 12 original words and control/data flow are:
 *   @0x196bc4 e92d4010  push {r4, lr}; preserve receiver and return address.
 *   @0x196bc8 e1a04000  mov r4, r0; retain the receiver across the call.
 *   @0x196bcc ebfcf02c  bl Code_Variable_FindAlloc_Slot_From_Name(r0, r1);
 *                       signed slot index returns in r0.
 *   @0x196bd0 e5943004  ldr r3, [r4, #4]; reload the live raw table base
 *                       only after the resolver call.
 *   @0x196bd4 e3530000  cmp r3, #0.
 *   @0x196bd8 e1a01000  mov r1, r0; preserve the exact slot for fallback.
 *   @0x196bdc 0a000001  beq 0x196be8 when the reloaded base is zero.
 *   @0x196be0 e0830200  add r0, r3, r0, lsl #4; ARM32 word-wrapping address.
 *   @0x196be4 e8bd8010  pop {r4, pc}; return the direct table address.
 *   @0x196be8 e1a00004  mov r0, r4; restore receiver for fallback.
 *   @0x196bec e8bd4010  pop {r4, lr}; restore frame before the tail branch.
 *   @0x196bf0 eaffff9e  b YYObjectBase::InternalGetYYVar with slot in r1.
 * No literal-pool words belong to this function. The declared RValue* result
 * is a candidate pointer ABI; original source-level return spelling is open.
 * This is a static candidate only; it makes no runtime-equivalence claim and
 * asserts no complete YYObjectBase or RValue layout.
 */
RValue *YYObjectBase::FindOrAllocValue(const char *name) {
    const int slot = Code_Variable_FindAlloc_Slot_From_Name(this, name); // @0x196bcc

    /* @0x196bd0 reloads the receiver's raw +0x04 word after the resolver.
     * object_wire uses a target-word aliasing view and integer address math;
     * this reads one observed word, not a claimed complete object layout. */
    const uint32_t tableBase = object_wire::read(object_wire::address(this), 0x04u);

    if (tableBase != 0u) { // @0x196bd4-0x196be0: null-base branch and direct slot address
        /* The slot remains signed at the helper boundary. Conversion to uint32_t,
         * shift and addition intentionally provide ARM32 modulo-2^32 arithmetic,
         * including for negative slots, without C++ pointer arithmetic. */
        const uint32_t slotOffset = static_cast<uint32_t>(slot) << 4u;
        const uint32_t valueAddress = tableBase + slotOffset;
        return reinterpret_cast<RValue *>(static_cast<uintptr_t>(valueAddress)); // @0x196be4
    }

    return InternalGetYYVar(slot); // @0x196be8-0x196bf0: exact signed slot; fallback tail path
}
