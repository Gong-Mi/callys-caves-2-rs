#include "object_internal.hpp"

class CInstance;

/* Raw ABI seams whose bodies are outside this translation unit. The return
 * words from YYGetString and vmGetCallStack are consumed as string pointers,
 * but Itanium mangling does not encode either source-level return spelling. */
extern "C" uint32_t yyGetStringWord(const RValue *, int)
    __asm__("_Z11YYGetStringPK6RValuei");
extern "C" void standardBuiltInObjectConstructor(
    RValue &, CInstance *, CInstance *, int, RValue *)
    __asm__("_Z35JS_StandardBuiltInObjectConstructorR6RValueP9CInstanceS2_iPS_");
extern "C" void determinePotentialRoot(YYObjectBase *, YYObjectBase *)
    __asm__("_Z22DeterminePotentialRootP12YYObjectBaseS0_");
extern "C" void addStringProperty(YYObjectBase *, const char *, const char *, int)
    __asm__("_ZN12YYObjectBase3AddEPKcS1_i");
extern "C" uint32_t vmGetCallStackWord()
    __asm__("_Z14vmGetCallStackv");
extern "C" void addObjectProperty(YYObjectBase *, const char *, YYObjectBase *, int)
    __asm__("_ZN12YYObjectBase3AddEPKcPS_i");
extern "C" uint32_t g_nInstanceVariables;
extern "C" uint32_t g_YYJSStandardBuiltInObjectPrototype;

namespace {
constexpr char kEmpty[] = "";             // pool target 0x32eb3e
constexpr char kError[] = "Error";        // pool target 0x35592c
constexpr char kMessage[] = "message";    // pool target 0x34978c
constexpr char kName[] = "name";          // pool target 0x330810
constexpr char kCallstack[] = "callstack"; // pool target 0x355934
constexpr char kConstructor[] = "constructor"; // pool target 0x35552c

inline const char *textFromWord(uint32_t word) {
    return reinterpret_cast<const char *>(static_cast<uintptr_t>(word));
}
inline YYObjectBase *objectFromWord(uint32_t word) {
    return reinterpret_cast<YYObjectBase *>(static_cast<uintptr_t>(word));
}
} // namespace

/* _Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_
 * @0x243de0: defined GLOBAL STT_FUNC, ARM state, 452 bytes / 113 words.
 * Original body SHA-256: b41755ef126b91d23064a50bc731e60b15ff95fef0f25c33e7f6cf6519ad3cf5.
 * The exact 105 instruction words and 8 literal-pool words are listed below.
 * The stack parameters are arg5 at entry SP+0, arg6 at +4, arg7 at +8;
 * the known F_JSTypeErrorCall caller confirms this register/stack reorder.
 * Return spelling is not encoded; this candidate uses void because the known
 * wrapper discards r0. No complete YYObjectBase/RValue layout is asserted.
 *
 * Every address/word below is from the fixed original ELF. Pool entries are
 * data, not executable instructions, even where ARM decodes them as opcodes.
 * @0x243de0 e92d4ff0 push {r4, r5, r6, r7, r8, r9, r10, r11, lr}
 * @0x243de4 e24dd00c sub sp, sp, #12
 * @0x243de8 e59fa194 ldr r10, [pc, #0x194]       @ 0x243f84 <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x1a4>
 * @0x243dec e1a08000 mov r8, r0
 * @0x243df0 e59d4034 ldr r4, [sp, #0x34]
 * @0x243df4 e1a05001 mov r5, r1
 * @0x243df8 e1a06002 mov r6, r2
 * @0x243dfc e08fa00a add r10, pc, r10
 * @0x243e00 e3540000 cmp r4, #0
 * @0x243e04 e1a0b003 mov r11, r3
 * @0x243e08 e59d9030 ldr r9, [sp, #0x30]
 * @0x243e0c e59d7038 ldr r7, [sp, #0x38]
 * @0x243e10 da000003 ble 0x243e24 <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x44> @ imm = #0xc
 * @0x243e14 e1a00007 mov r0, r7
 * @0x243e18 e3a01000 mov r1, #0
 * @0x243e1c ebfa31ab bl 0xd04d0 <_Z11YYGetStringPK6RValuei> @ imm = #-0x173954
 * @0x243e20 e1a0a000 mov r10, r0
 * @0x243e24 e1a03004 mov r3, r4
 * @0x243e28 e1a02009 mov r2, r9
 * @0x243e2c e1a0100b mov r1, r11
 * @0x243e30 e1a00006 mov r0, r6
 * @0x243e34 e58d7000 str r7, [sp]
 * @0x243e38 ebffe31f bl 0x23cabc <_Z35JS_StandardBuiltInObjectConstructorR6RValueP9CInstanceS2_iPS_> @ imm = #-0x7384
 * @0x243e3c e5964000 ldr r4, [r6]
 * @0x243e40 e1a01005 mov r1, r5
 * @0x243e44 e5845018 str r5, [r4, #0x18]
 * @0x243e48 e1a00004 mov r0, r4
 * @0x243e4c ebfd362f bl 0x191710 <_Z22DeterminePotentialRootP12YYObjectBaseS0_> @ imm = #-0xb2744
 * @0x243e50 e594c028 ldr r12, [r4, #0x28]
 * @0x243e54 e59f312c ldr r3, [pc, #0x12c]        @ 0x243f88 <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x1a8>
 * @0x243e58 e1a0200a mov r2, r10
 * @0x243e5c e59f1128 ldr r1, [pc, #0x128]        @ 0x243f8c <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x1ac>
 * @0x243e60 e38cc001 orr r12, r12, #1
 * @0x243e64 e08f3003 add r3, pc, r3
 * @0x243e68 e584c028 str r12, [r4, #0x28]
 * @0x243e6c e1a00004 mov r0, r4
 * @0x243e70 e08f1001 add r1, pc, r1
 * @0x243e74 e5843040 str r3, [r4, #0x40]
 * @0x243e78 e3a03000 mov r3, #0
 * @0x243e7c ebfd5709 bl 0x199aa8 <_ZN12YYObjectBase3AddEPKcS1_i> @ imm = #-0xaa3dc
 * @0x243e80 e59f1108 ldr r1, [pc, #0x108]        @ 0x243f90 <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x1b0>
 * @0x243e84 e1a02008 mov r2, r8
 * @0x243e88 e3a03000 mov r3, #0
 * @0x243e8c e08f1001 add r1, pc, r1
 * @0x243e90 e1a00004 mov r0, r4
 * @0x243e94 ebfd5703 bl 0x199aa8 <_ZN12YYObjectBase3AddEPKcS1_i> @ imm = #-0xaa3f4
 * @0x243e98 ebfa5ea5 bl 0xdb934 <_Z14vmGetCallStackv> @ imm = #-0x16856c
 * @0x243e9c e59f10f0 ldr r1, [pc, #0xf0]         @ 0x243f94 <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x1b4>
 * @0x243ea0 e3a03000 mov r3, #0
 * @0x243ea4 e08f1001 add r1, pc, r1
 * @0x243ea8 e1a02000 mov r2, r0
 * @0x243eac e1a00004 mov r0, r4
 * @0x243eb0 ebfd56fc bl 0x199aa8 <_ZN12YYObjectBase3AddEPKcS1_i> @ imm = #-0xaa410
 * @0x243eb4 e59f30dc ldr r3, [pc, #0xdc]         @ 0x243f98 <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x1b8>
 * @0x243eb8 e3e014ff mvn r1, #-16777216
 * @0x243ebc e3a02000 mov r2, #0
 * @0x243ec0 e79f3003 ldr r3, [pc, r3]
 * @0x243ec4 e5930000 ldr r0, [r3]
 * @0x243ec8 ebfd36af bl 0x19198c <_ZN12YYObjectBase5AllocEjib> @ imm = #-0xb2544
 * @0x243ecc e59f10c8 ldr r1, [pc, #0xc8]         @ 0x243f9c <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x1bc>
 * @0x243ed0 e5962000 ldr r2, [r6]
 * @0x243ed4 e3a03006 mov r3, #6
 * @0x243ed8 e08f1001 add r1, pc, r1
 * @0x243edc e1a05000 mov r5, r0
 * @0x243ee0 ebfd5561 bl 0x19946c <_ZN12YYObjectBase3AddEPKcPS_i> @ imm = #-0xaaa7c
 * @0x243ee4 e59f30b4 ldr r3, [pc, #0xb4]         @ 0x243fa0 <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x1c0>
 * @0x243ee8 e1a00005 mov r0, r5
 * @0x243eec e79f3003 ldr r3, [pc, r3]
 * @0x243ef0 e5931000 ldr r1, [r3]
 * @0x243ef4 e5851018 str r1, [r5, #0x18]
 * @0x243ef8 ebfd3604 bl 0x191710 <_Z22DeterminePotentialRootP12YYObjectBaseS0_> @ imm = #-0xb27f0
 * @0x243efc e5941004 ldr r1, [r4, #0x4]
 * @0x243f00 e3510000 cmp r1, #0
 * @0x243f04 0a00000c beq 0x243f3c <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x15c> @ imm = #0x30
 * @0x243f08 e5815000 str r5, [r1]
 * @0x243f0c e1a00004 mov r0, r4
 * @0x243f10 e1a01005 mov r1, r5
 * @0x243f14 ebfd35fd bl 0x191710 <_Z22DeterminePotentialRootP12YYObjectBaseS0_> @ imm = #-0xb280c
 * @0x243f18 e5941004 ldr r1, [r4, #0x4]
 * @0x243f1c e3510000 cmp r1, #0
 * @0x243f20 13a03006 movne r3, #6
 * @0x243f24 1581300c strne r3, [r1, #0xc]
 * @0x243f28 0a000007 beq 0x243f4c <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x16c> @ imm = #0x1c
 * @0x243f2c e3a03006 mov r3, #6
 * @0x243f30 e5813008 str r3, [r1, #0x8]
 * @0x243f34 e28dd00c add sp, sp, #12
 * @0x243f38 e8bd8ff0 pop {r4, r5, r6, r7, r8, r9, r10, r11, pc}
 * @0x243f3c e1a00004 mov r0, r4
 * @0x243f40 ebfd4aca bl 0x196a70 <_ZN12YYObjectBase16InternalGetYYVarEi> @ imm = #-0xad4d8
 * @0x243f44 e1a01000 mov r1, r0
 * @0x243f48 eaffffee b 0x243f08 <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x128> @ imm = #-0x48
 * @0x243f4c e1a00004 mov r0, r4
 * @0x243f50 ebfd4ac6 bl 0x196a70 <_ZN12YYObjectBase16InternalGetYYVarEi> @ imm = #-0xad4e8
 * @0x243f54 e5941004 ldr r1, [r4, #0x4]
 * @0x243f58 e3a03006 mov r3, #6
 * @0x243f5c e3510000 cmp r1, #0
 * @0x243f60 e580300c str r3, [r0, #0xc]
 * @0x243f64 1afffff0 bne 0x243f2c <_Z15NativeErrorCallPKcP12YYObjectBaseR6RValueP9CInstanceS6_iPS3_+0x14c> @ imm = #-0x40
 * @0x243f68 e1a00004 mov r0, r4
 * @0x243f6c ebfd4abf bl 0x196a70 <_ZN12YYObjectBase16InternalGetYYVarEi> @ imm = #-0xad504
 * @0x243f70 e3a03006 mov r3, #6
 * @0x243f74 e1a01000 mov r1, r0
 * @0x243f78 e5813008 str r3, [r1, #0x8]
 * @0x243f7c e28dd00c add sp, sp, #12
 * @0x243f80 e8bd8ff0 pop {r4, r5, r6, r7, r8, r9, r10, r11, pc}
 * @0x243f84 000ead3a literal pool: PC-relative empty-string displacement (ADD at 0x243dfc)
 * @0x243f88 00111ac0 literal pool: PC-relative Error string displacement (ADD at 0x243e64)
 * @0x243f8c 00105914 literal pool: PC-relative message key displacement (ADD at 0x243e70)
 * @0x243f90 000ec97c literal pool: PC-relative name key displacement (ADD at 0x243e8c)
 * @0x243f94 00111a88 literal pool: PC-relative callstack key displacement (ADD at 0x243ea4)
 * @0x243f98 001a9e54 literal pool: PC-relative GOT slot displacement (LDR at 0x243ec0)
 * @0x243f9c 0011164c literal pool: PC-relative constructor key displacement (ADD at 0x243ed8)
 * @0x243fa0 001a9db4 literal pool: PC-relative GOT slot displacement (LDR at 0x243eec)
 */
void NativeErrorCall(const char *errorName, YYObjectBase *objectArgument,
                     RValue &result, CInstance *firstInstance,
                     CInstance *secondInstance, int argumentCount,
                     RValue *arguments) __attribute__((noinline));

void NativeErrorCall(const char *errorName, YYObjectBase *objectArgument,
                     RValue &result, CInstance *firstInstance,
                     CInstance *secondInstance, int argumentCount,
                     RValue *arguments) {
    const uint32_t resultAddress = object_wire::address(&result);

    /* @0x243de8-0x243e20: default the message to the empty pool string; only
     * signed argumentCount > 0 calls YYGetString(arguments, 0). No null guard
     * is added around arguments or the returned word. */
    uint32_t messageWord = object_wire::address(kEmpty);
    if (argumentCount > 0) { // cmp/ble @0x243e00/04
        messageWord = yyGetStringWord(arguments, 0); // @0x243e10-0x243e1c
    }

    /* @0x243e24-0x243e38: same RValue&, instances, signed count and argument
     * vector are passed to the built-in constructor in that order. */
    standardBuiltInObjectConstructor(result, firstInstance, secondInstance,
                                    argumentCount, arguments);

    /* @0x243e3c-0x243e4c: reload result.low after the constructor; publish
     * argument 2 at raw object+0x18 before the root helper call. */
    const uint32_t objectWord = object_wire::read(resultAddress, 0x00u);
    YYObjectBase *const object = objectFromWord(objectWord);
    const uint32_t objectArgumentWord = object_wire::address(objectArgument);
    object_wire::write(objectWord, 0x18u, objectArgumentWord);
    determinePotentialRoot(object, objectArgument); // @0x243e48-0x243e4c

    /* @0x243e50-0x243e74: live +0x28 read/OR-1/write, then raw +0x40 gets
     * the exact "Error" literal. These offsets are not assigned field names. */
    const uint32_t rootFlags = object_wire::read(objectWord, 0x28u);
    object_wire::write(objectWord, 0x28u, rootFlags | 1u);
    object_wire::write(objectWord, 0x40u, object_wire::address(kError));

    /* @0x243e6c-0x243e98: ordered property calls; each result is ignored.
     * The third value is the raw r0 from vmGetCallStack, passed unchanged as
     * the value word to Add(const char*, const char*, int). */
    addStringProperty(object, kMessage, textFromWord(messageWord), 0);
    addStringProperty(object, kName, errorName, 0);
    const uint32_t callStackWord = vmGetCallStackWord(); // @0x243e98
    addStringProperty(object, kCallstack, textFromWord(callStackWord), 0);

    /* @0x243eb4-0x243ec8: read the 4-byte g_nInstanceVariables object through
     * its R_ARM_RELATIVE GOT slot, then call Alloc(size, 0x00ffffff, false). */
    const uint32_t requested = object_wire::read(
        object_wire::address(&g_nInstanceVariables), 0x00u);
    YYObjectBase *const allocated =
        YYObjectBase::Alloc(requested, 0x00ffffff, false);

    /* @0x243ecc-0x243ee0: result.low is read again after Alloc; this Add edge
     * is the distinct (const char*, YYObjectBase*, int) overload. */
    const uint32_t currentObjectWord = object_wire::read(resultAddress, 0x00u);
    addObjectProperty(allocated, kConstructor,
                      objectFromWord(currentObjectWord), 6);

    /* @0x243ee4-0x243ef8: re-read the prototype global after the Add call,
     * store it at raw allocated+0x18, then call the root helper. */
    const uint32_t prototypeWord = object_wire::read(
        object_wire::address(&g_YYJSStandardBuiltInObjectPrototype), 0x00u);
    const uint32_t allocatedAddress = object_wire::address(allocated);
    object_wire::write(allocatedAddress, 0x18u, prototypeWord);
    determinePotentialRoot(allocated, objectFromWord(prototypeWord));

    /* @0x243efc-0x243f14: use existing raw object+0x04 if nonzero; otherwise
     * perform InternalGetYYVar(0), then write allocated into the returned
     * slot. The following root call is unconditional on either branch. */
    uint32_t valueSlotAddress = object_wire::read(objectWord, 0x04u);
    if (valueSlotAddress == 0u) {
        RValue *const valueSlot = object->InternalGetYYVar(0); // @0x243f3c-0x243f40
        valueSlotAddress = object_wire::address(valueSlot);
    }
    object_wire::write(valueSlotAddress, 0x00u, allocatedAddress); // @0x243f08
    determinePotentialRoot(object, allocated); // @0x243f0c-0x243f14

    /* @0x243f18-0x243f38: reload raw +0x04 after the helper. Nonzero writes
     * +0x0c then +0x08. A zero reload makes another InternalGetYYVar(0), writes
     * +0x0c through its returned pointer, and re-reads +0x04 before the +0x08
     * destination decision. */
    valueSlotAddress = object_wire::read(objectWord, 0x04u);
    if (valueSlotAddress != 0u) {
        object_wire::write(valueSlotAddress, 0x0cu, 6u); // @0x243f24
    } else {
        RValue *const firstLookup = object->InternalGetYYVar(0); // @0x243f4c-0x243f50
        valueSlotAddress = object_wire::read(objectWord, 0x04u); // @0x243f54
        object_wire::write(object_wire::address(firstLookup), 0x0cu, 6u); // @0x243f60
        if (valueSlotAddress == 0u) {
            RValue *const secondLookup = object->InternalGetYYVar(0); // @0x243f68-0x243f6c
            object_wire::write(object_wire::address(secondLookup), 0x08u, 6u); // @0x243f78
            return;
        }
    }
    object_wire::write(valueSlotAddress, 0x08u, 6u); // @0x243f2c / @0x243f78
}
