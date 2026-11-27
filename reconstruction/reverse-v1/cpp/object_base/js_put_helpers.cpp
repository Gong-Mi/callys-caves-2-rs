#include "object_helpers.hpp"
#include "../scripting/context_stack.hpp"
#include "../scripting/script_runtime.hpp"
#include "../vm_exec/vm_exec.hpp"
#include "../vm_exec/vm_entry_runtime.hpp"

/* Static ARM32 recovery on the pinned libyoyo image
 * 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a.
 * Seven JS write-path bodies cover type errors, array dispatch plus JSArrayPut;
 * the SetArrayEntry array-slot provider and five YYObjectBase::Add ABI entries
 * are recovered in this shared TU alongside property definition, argument
 * slots, accessor dispatch, JS_Object_Put, and YYError. RValue/object fields
 * remain wire images; no complete class layout or source-level ownership API
 * is inferred here.
 */
class CInstance;

extern void YYCreateString(RValue *, const char *); // _Z14YYCreateStringP6RValuePKc @ 0xe5258
extern void F_JSTypeErrorCall(RValue &, CInstance *, CInstance *, int, RValue *);
// _Z17F_JSTypeErrorCallR6RValueP9CInstanceS2_iPS_ @ 0x244134; return unused
extern void F_JSThrow(RValue &, CInstance *, CInstance *, int, RValue *);
// _Z9F_JSThrowR6RValueP9CInstanceS2_iPS_ @ 0x24e33c; return unused
uint32_t JSArrayPut(RValue *, RValue *, RValue *) __attribute__((noinline)); // _Z10JSArrayPutP6RValueS0_S0_ @ 0x247c68
void JS_DefineOwnProperty(YYObjectBase *, const char *, RValue *, bool)
    __attribute__((noinline));
// _Z20JS_DefineOwnPropertyP12YYObjectBasePKcP6RValueb @ 0x248394
extern "C" long atol(const char *); // PLT @ 0xb66c4
extern "C" int strcmp(const char *, const char *); // PLT @ 0xb6574; R_ARM_JUMP_SLOT @ 0x3f1c8c
extern "C" const uint8_t *volatile _ctype_; // R_ARM_GLOB_DAT @ .got 0x3ed988

namespace {
constexpr uint32_t kRValueKindWord = 0x0cu;
constexpr uint32_t kCleanupKindPredicateMask = 0x00fffffcu;
} // namespace

void JSThrowTypeError(const char *message) {
    /* 0x24e58c..0x24e5c8: allocate a 60-byte frame and place three 16-byte
     * RValue images at SP+8, SP+24, and SP+40. The first two are zeroed before
     * YYCreateString; the third is intentionally not initialized until after
     * F_JSTypeErrorCall. */
    ObjectValueImage messageValue;
    ObjectValueImage callValue;
    ObjectValueImage thrownValue;
    const uint32_t messageAddress = object_wire::address(&messageValue);
    const uint32_t callAddress = object_wire::address(&callValue);
    const uint32_t thrownAddress = object_wire::address(&thrownValue);

    object_wire::write(messageAddress, 0x00u, 0u); // 0x24e5ac
    object_wire::write(messageAddress, 0x04u, 0u); // 0x24e5b0
    object_wire::write(messageAddress, 0x08u, 0u); // 0x24e5b4
    object_wire::write(messageAddress, 0x0cu, 0u); // 0x24e5b8
    object_wire::write(callAddress, 0x00u, 0u);    // 0x24e5bc
    object_wire::write(callAddress, 0x04u, 0u);    // 0x24e5c0
    object_wire::write(callAddress, 0x08u, 0u);    // 0x24e5c4
    object_wire::write(callAddress, 0x0cu, 0u);    // 0x24e5c8

    /* 0x24e5cc: the caller's exact message pointer is materialized into the
     * first RValue before the type-error invocation. */
    YYCreateString(reinterpret_cast<RValue *>(&messageValue), message);

    /* 0x24e5d0..0x24e5e4: (callValue, nullptr, nullptr, 1, &messageValue).
     * The null arguments are still passed; they are not guarded away. */
    F_JSTypeErrorCall(*reinterpret_cast<RValue *>(&callValue), nullptr, nullptr,
                      1, reinterpret_cast<RValue *>(&messageValue));

    /* 0x24e5e8..0x24e60c: initialize the final RValue only after the first
     * helper returns, then call F_JSThrow with callValue as its fifth arg. */
    object_wire::write(thrownAddress, 0x00u, 0u); // 0x24e5fc
    object_wire::write(thrownAddress, 0x04u, 0u); // 0x24e600
    object_wire::write(thrownAddress, 0x08u, 0u); // 0x24e604
    object_wire::write(thrownAddress, 0x0cu, 0u); // 0x24e608
    F_JSThrow(*reinterpret_cast<RValue *>(&thrownValue), nullptr, nullptr, 1,
              reinterpret_cast<RValue *>(&callValue));

    /* 0x24e610..0x24e6a4: for the first two temporaries, test the next image's
     * kind before clearing the current image's low/aux words and setting its
     * kind to 5. The last image is conditionally freed but not then cleared.
     * The original predicate is ((kind - 1) & 0x00fffffc) == 0. */
    const uint32_t messageKindMinusOne =
        object_wire::read(messageAddress, kRValueKindWord) - 1u;
    if ((messageKindMinusOne & kCleanupKindPredicateMask) == 0u) {
        FREE_RValue__Pre(reinterpret_cast<RValue *>(&messageValue));
    }

    const uint32_t callKindMinusOne =
        object_wire::read(callAddress, kRValueKindWord) - 1u;
    object_wire::write(messageAddress, 0x08u, 0u); // 0x24e630
    object_wire::write(messageAddress, 0x00u, 0u); // 0x24e63c
    object_wire::write(messageAddress, kRValueKindWord, 5u); // 0x24e644
    if ((callKindMinusOne & kCleanupKindPredicateMask) == 0u) {
        FREE_RValue__Pre(reinterpret_cast<RValue *>(&callValue));
    }

    const uint32_t thrownKindMinusOne =
        object_wire::read(thrownAddress, kRValueKindWord) - 1u;
    object_wire::write(callAddress, 0x08u, 0u); // 0x24e65c
    object_wire::write(callAddress, 0x00u, 0u); // 0x24e668
    object_wire::write(callAddress, kRValueKindWord, 5u); // 0x24e670
    if ((thrownKindMinusOne & kCleanupKindPredicateMask) == 0u) {
        FREE_RValue__Pre(reinterpret_cast<RValue *>(&thrownValue));
    }
}

void JS_Array_Put(YYObjectBase *object, RValue *value, const char *name) {
    /* 0x24861c..0x24863c: load the _ctype_ pointer once, then consume the
     * first unsigned byte of name with post-increment. There is no null guard.
     */
    const uint8_t *const classFlags = _ctype_;
    const auto *cursor = reinterpret_cast<const uint8_t *>(name);
    uint8_t character = *cursor++;

    /* 0x248640..0x248698: while the current byte is nonzero, read exactly
     * classFlags[byte+1] and test bit 2 (value 4). A clear bit selects the
     * ordinary property definition; a set bit advances to the next byte. */
    while (character != 0u) {
        const uint8_t flags = classFlags[static_cast<uint32_t>(character) + 1u];
        if ((flags & 4u) == 0u) {
            JS_DefineOwnProperty(object, name, value, false);
            return;
        }
        character = *cursor++;
    }

    /* 0x24864c..0x24867c: parse the original name with atol, store its signed
     * 32-bit result as an exact binary64 in a local RValue, and construct the
     * array receiver RValue. Only the words written by the original are set;
     * index auxiliary and receiver high/aux words remain untouched. */
    const int32_t signedIndex = static_cast<int32_t>(atol(name));
    ObjectValueImage indexValue;
    ObjectValueImage arrayValue;
    const uint32_t indexAddress = object_wire::address(&indexValue);
    const uint32_t arrayAddress = object_wire::address(&arrayValue);
    object_wire::write(arrayAddress, 0x00u, object_wire::address(object)); // 0x248660
    object_wire::write(indexAddress, kRValueKindWord, character); // 0x248668
    object_wire::write(arrayAddress, kRValueKindWord, 6u); // 0x24866c

    const double indexAsDouble = static_cast<double>(signedIndex); // 0x248670..0x248678
    using DoubleAlias = double __attribute__((may_alias));
    *reinterpret_cast<volatile DoubleAlias *>(
        static_cast<uintptr_t>(indexAddress)) = indexAsDouble; // one 8-byte store, 0x24867c

    /* 0x248680: first arg is the synthetic array RValue, second is the parsed
     * numeric key, third is the original assigned value. */
    JSArrayPut(reinterpret_cast<RValue *>(&arrayValue),
               reinterpret_cast<RValue *>(&indexValue), value);
}

extern "C" uint32_t JSArraySetArrayEntry(YYObjectBase *, uint32_t, RValue *)
    __attribute__((noinline)) __asm__("_Z13SetArrayEntryP12YYObjectBasejP6RValue"); // candidate body below @ 0x247904
extern "C" void YYObjectBaseAddOpaqueValue(YYObjectBase *, const char *, void *, int)
    __attribute__((noinline)) __asm__("_ZN12YYObjectBase3AddEPKcPvi"); // candidate body below @ 0x199b20

/* @0x247c68..0x247d44 (55 words; final word is the PC-relative "Array"
 * literal). Preserve the raw receiver register as it changes from the array
 * image's +0 payload to the value reached through object+0x04/+0x10 (or the
 * direct InternalGetYYVar(1) result). Return r0 as an opaque word: only the
 * successful SetArrayEntry path preserves a nonzero result, and the caller
 * ignores it; source return spelling is not inferred. */
uint32_t JSArrayPut(RValue *arrayValue, RValue *indexValue, RValue *assignedValue) {
    if (arrayValue == nullptr) {                                     // 0x247c68
        return 0u;                                                    // prologue/pop preserves the null r0
    }

    const uint32_t arrayImageAddress = object_wire::address(arrayValue);
    if (object_wire::read(arrayImageAddress, 0x0cu) != 6u) {          // 0x247c7c..84
        return 0u;                                                    // 0x247c88
    }

    uint32_t receiverAddress = object_wire::read(arrayImageAddress, 0x00u); // 0x247c90
    const uint32_t arrayTypeNameAddress = object_wire::read(receiverAddress, 0x40u); // 0x247c98
    const char *const arrayTypeName = reinterpret_cast<const char *>(
        static_cast<uintptr_t>(arrayTypeNameAddress));
    if (strcmp(arrayTypeName, "Array") == 0) {                       // 0x247c94..a8; pool 0x247d40
        YYObjectBase *const arrayObject = reinterpret_cast<YYObjectBase *>(
            static_cast<uintptr_t>(receiverAddress));
        const uint32_t variablesAddress =
            object_wire::read(receiverAddress, 0x04u);                // 0x247cac
        uint32_t slotSourceAddress;
        if (variablesAddress == 0u) {                                // 0x247cb0..b4
            RValue *const fetchedValue = arrayObject->InternalGetYYVar(1); // 0x247d30..38
            slotSourceAddress = object_wire::address(fetchedValue);    // r0 retained across branch to 0x247cbc
        } else {
            slotSourceAddress = variablesAddress + 0x10u;             // 0x247cb8
        }

        const uint32_t indexAddress = object_wire::address(indexValue);
        const uint32_t indexKind = object_wire::read(indexAddress, 0x0cu); // 0x247cbc
        receiverAddress = object_wire::read(slotSourceAddress, 0x00u); // 0x247cc0; r7 becomes this word
        if (indexKind == 0u) {                                        // 0x247cc4..c8
            const uint32_t indexLow = object_wire::read(indexAddress, 0x00u); // 0x247ccc
            const uint32_t indexHigh = object_wire::read(indexAddress, 0x04u);
            uint32_t indexMismatch;
            uint32_t convertedIndexBits;
            __asm__ volatile(
                "vmov d5, %[low], %[high]\n\t"                      // 0x247cd0
                "vcvt.s32.f64 s13, d5\n\t"                         // 0x247cd4
                "vcvt.f64.s32 d7, s13\n\t"                         // 0x247cd8
                "vcmp.f64 d5, d7\n\t"                             // 0x247cdc
                "vmrs APSR_nzcv, fpscr\n\t"                        // 0x247ce0
                "movne %[mismatch], #1\n\t"                        // bne 0x247ce4
                "moveq %[mismatch], #0\n\t"
                "vmov %[converted], s13"
                : [mismatch] "=&r"(indexMismatch),
                  [converted] "=&r"(convertedIndexBits)
                : [low] "r"(indexLow), [high] "r"(indexHigh)
                : "d5", "d7", "s13", "cc", "memory");
            if (indexMismatch == 0u) {
                const int32_t signedIndex = static_cast<int32_t>(convertedIndexBits);
                if (signedIndex >= 0) {                              // 0x247ce8..f0
                    const uint32_t setResult = JSArraySetArrayEntry(
                        reinterpret_cast<YYObjectBase *>(
                            static_cast<uintptr_t>(receiverAddress)),
                        static_cast<uint32_t>(signedIndex), assignedValue); // 0x247cf4..d00
                    if (setResult != 0u) {
                        return setResult;                             // 0x247d04..0c
                    }
                }
            }
        }
    }

    /* Generic-key fallback is shared by the non-"Array" path and rejected
     * numeric-index paths. Both indirections of the key and the exact
     * Add(const char*, void*, int) provider remain explicit; no substitute
     * overload or local stub is used. */
    const uint32_t indexAddress = object_wire::address(indexValue);
    const uint32_t indexReferenceAddress =
        object_wire::read(indexAddress, 0x00u);                       // 0x247d10
    const uint32_t keyAddress =
        object_wire::read(indexReferenceAddress, 0x00u);              // 0x247d20
    YYObjectBaseAddOpaqueValue(
        reinterpret_cast<YYObjectBase *>(static_cast<uintptr_t>(receiverAddress)),
        reinterpret_cast<const char *>(static_cast<uintptr_t>(keyAddress)),
        reinterpret_cast<void *>(assignedValue), 0);                  // 0x247d24
    return 0u;                                                        // 0x247d28
}

/* @0x248394..0x2483d8: own-property callback selection. A callback found on a
 * prototype is still called with the original object and original four ABI
 * arguments. The wrapper's callers discard r0; the callback and +0x54 source
 * field roles remain unproved. */
namespace {
using DefineOwnPropertyHook = void (*)(YYObjectBase *, const char *, RValue *, bool);
}

void JS_DefineOwnProperty(YYObjectBase *object, const char *name, RValue *value,
                          bool statusFlag) {
    const uint32_t objectAddress = object_wire::address(object);
    uint32_t hookAddress = object_wire::read(objectAddress, 0x54u); // 0x248398
    if (hookAddress != 0u) {                                         // 0x24839c, 0x2483cc
        reinterpret_cast<DefineOwnPropertyHook>(
            static_cast<uintptr_t>(hookAddress))(object, name, value, statusFlag);
        return;
    }

    uint32_t cursor = object_wire::read(objectAddress, 0x18u);        // 0x2483a4
    while (cursor != 0u) {                                          // 0x2483a8, 0x2483ac
        hookAddress = object_wire::read(cursor, 0x54u);              // 0x2483c0
        if (hookAddress != 0u) {                                     // 0x2483c4, 0x2483c8
            reinterpret_cast<DefineOwnPropertyHook>(
                static_cast<uintptr_t>(hookAddress))(object, name, value, statusFlag);
            return;
        }
        cursor = object_wire::read(cursor, 0x18u);                   // 0x2483b4
    }
    /* 0x2483d4 restores the saved pair; 0x2483d8 tail-branches to the actual
     * same-module body. The observed callers do not consume its r0 word. */
    JS_DefineOwnProperty_Internal(object, name, value, statusFlag);
}

/* @0x2499cc..0x249cdc (196 words; final word at 0x249cd8 is a literal pool
 * item). The input name is classified byte-by-byte before any numeric parse.
 * Raw +0xNN fields and the 16-byte slot stride are observations only: this
 * does not claim a complete arguments-object or RValue layout. */
void JS_Argument_Put(YYObjectBase *object, RValue *value, const char *name) {
    const uint32_t objectAddress = object_wire::address(object);
    const uint32_t valueAddress = object_wire::address(value);
    uint32_t objectVariables;
    uint32_t argumentBaseWord;
    uint32_t destinationAddress;
    uint32_t rawKind;
    uint32_t oldKind;
    uint32_t refAddress;
    uint32_t refCount;
    uint32_t releasePredicate;
    uint32_t inputKindWord;
    uint32_t inputAuxiliary;
    uint32_t dispatchKind;

    PushContextStack(object);                                        // 0x2499dc
    const uint8_t *const classFlags = _ctype_;                       // 0x2499e0..0x2499ec; pool 0x249cd8 -> slot 0x3ed988
    const auto *cursor = reinterpret_cast<const uint8_t *>(name);    // 0x2499e4
    uint32_t keyByte = *cursor++;                                    // 0x2499f0
    bool defineNamedProperty = false;
    while (keyByte != 0u) {                                          // 0x2499f4, 0x2499f8
        const uint32_t flagIndex = keyByte + 1u;                     // 0x2499f8 add + 0x249aec load [base+byte+1]
        const uint8_t flags = classFlags[flagIndex];                  // 0x249aec
        if ((flags & 4u) == 0u) {                                    // 0x249af0..0x249af8
            defineNamedProperty = true;
            break;
        }
        keyByte = *cursor++;                                         // loop to 0x2499f0
    }

    if (defineNamedProperty) {                                       // 0x2499f8 -> 0x249aec
        JS_DefineOwnProperty(object, name, value, false);            // 0x249afc..0x249b08
        PopContextStack();                                           // 0x249b10 tail branch
        return;                                                      // 0x249b0c
    }

    const uint32_t argumentIndex =
        static_cast<uint32_t>(static_cast<int32_t>(atol(name)));     // 0x249a00..0x249a04

    /* The first +0x04 read may create/select index 1; then the returned
     * RValue's low word is pushed. This call and the later +0x04 re-read are
     * distinct original paths, not a cached object-layout shortcut. */
    objectVariables = object_wire::read(objectAddress, 0x04u);        // 0x249a08
    if (objectVariables == 0u) {                                    // 0x249a0c..0x249a14
        RValue *const contextValue = object->InternalGetYYVar(1);    // 0x249c0c..0x249c14
        argumentBaseWord = object_wire::read(
            object_wire::address(contextValue), 0x00u);              // 0x249a1c
    } else {
        argumentBaseWord = object_wire::read(
            objectVariables + 0x10u, 0x00u);                         // 0x249a18..0x249a1c
    }
    PushContextStack(reinterpret_cast<YYObjectBase *>(
        static_cast<uintptr_t>(argumentBaseWord)));                   // 0x249a20

    objectVariables = object_wire::read(objectAddress, 0x04u);        // 0x249a24
    if (objectVariables == 0u) {                                    // 0x249a28..0x249a2c
        RValue *const contextValue = object->InternalGetYYVar(1);    // 0x249c60..0x249c68
        argumentBaseWord = object_wire::read(
            object_wire::address(contextValue), 0x00u);              // 0x249a34
    } else {
        argumentBaseWord = object_wire::read(
            objectVariables + 0x10u, 0x00u);                         // 0x249a30..0x249a34
    }
    const uint32_t argumentStorageBase = object_wire::read(
        argumentBaseWord, 0x04u);                                    // 0x249a38..0x249a3c
    if (argumentStorageBase == 0u) {                                 // 0x249a3c..0x249a40
        RValue *const indexedValue = object->InternalGetYYVar(
            static_cast<int32_t>(argumentIndex));                    // 0x249c70..0x249c74
        destinationAddress = object_wire::address(indexedValue);     // 0x249c78
    } else {
        destinationAddress = argumentStorageBase + (argumentIndex << 4u); // 0x249a44
    }

    rawKind = object_wire::read(destinationAddress, 0x0cu);           // 0x249a48
    oldKind = rawKind & 0x00ffffffu;                                 // 0x249a4c..0x249a50
    if (oldKind == 1u) {                                             // 0x249a50..0x249ba0
        refAddress = object_wire::read(destinationAddress, 0x00u);    // 0x249ba0
        if (refAddress != 0u) {                                     // 0x249ba4..0x249ba8
            LOCK_RVALUE_MUTEX();                                     // 0x249bac
            refCount = object_wire::read(refAddress, 0x04u) - 1u;   // 0x249bb0..0x249bb4
            object_wire::write(refAddress, 0x04u, refCount);        // 0x249bb8
            if (refCount == 0u) {                                   // 0x249bbc..0x249bc0
                YYFree(reinterpret_cast<const void *>(static_cast<uintptr_t>(
                    object_wire::read(refAddress, 0x00u))));         // 0x249bd4..0x249bd8
                object_wire::write(refAddress, 0x00u, refCount);     // 0x249bdc
                object_wire::write(refAddress, 0x08u, refCount);     // 0x249be0
                LOCK_RVALUE_MUTEX();                                 // 0x249be4
                refCount = object_wire::read(refAddress, 0x04u) - 1u; // 0x249be8..0x249bec
                object_wire::write(refAddress, 0x04u, refCount);     // 0x249bf0
                if (refCount == 0u) {                               // 0x249bf4..0x249bf8
                    YYFree(reinterpret_cast<const void *>(static_cast<uintptr_t>(
                        object_wire::read(refAddress, 0x00u))));     // 0x249c1c..0x249c20
                    object_wire::write(refAddress, 0x00u, refCount); // 0x249c24
                    object_wire::write(refAddress, 0x08u, refCount); // 0x249c28
                    LOCK_RVALUE_MUTEX();                             // 0x249c2c
                    refCount = object_wire::read(refAddress, 0x04u) - 1u; // 0x249c30..0x249c34
                    object_wire::write(refAddress, 0x04u, refCount); // 0x249c38
                    if (refCount == 0u) {                           // 0x249c3c..0x249c40
                        YYFree(reinterpret_cast<const void *>(static_cast<uintptr_t>(
                            object_wire::read(refAddress, 0x00u)))); // 0x249c80..0x249c84
                        object_wire::write(refAddress, 0x00u, refCount); // 0x249c88
                        object_wire::write(refAddress, 0x08u, refCount); // 0x249c8c
                        LOCK_RVALUE_MUTEX();                         // 0x249c90
                        refCount = object_wire::read(refAddress, 0x04u) - 1u; // 0x249c94..0x249c98
                        object_wire::write(refAddress, 0x04u, refCount); // 0x249c9c
                        if (refCount == 0u) {                       // 0x249ca0..0x249ca4
                            YYFree(reinterpret_cast<const void *>(static_cast<uintptr_t>(
                                object_wire::read(refAddress, 0x00u)))); // 0x249ca8..0x249cac
                            object_wire::write(refAddress, 0x00u, refCount); // 0x249cb4
                            object_wire::write(refAddress, 0x08u, refCount); // 0x249cb8
                            reinterpret_cast<_RefThing<const char *> *>(
                                static_cast<uintptr_t>(refAddress))->dec(); // 0x249cbc
                            ::operator delete(reinterpret_cast<void *>(
                                static_cast<uintptr_t>(refAddress))); // 0x249cc0..0x249cc4
                        }
                        /* The bne at 0x249ca4 lands at 0x249cc8; zero also
                         * falls through after its earlier dec/delete pair. */
                        UNLOCK_RVALUE_MUTEX();                       // 0x249cc8
                        ::operator delete(reinterpret_cast<void *>(
                            static_cast<uintptr_t>(refAddress)));   // 0x249ccc..0x249cd0
                        UNLOCK_RVALUE_MUTEX();                       // 0x249c44 (reached from branch 0x249cd4)
                        ::operator delete(reinterpret_cast<void *>(
                            static_cast<uintptr_t>(refAddress)));   // 0x249c48..0x249c4c
                        UNLOCK_RVALUE_MUTEX();                       // 0x249c50 -> 0x249bfc
                        ::operator delete(reinterpret_cast<void *>(
                            static_cast<uintptr_t>(refAddress)));   // 0x249c00..0x249c04
                        UNLOCK_RVALUE_MUTEX();                       // 0x249c08 -> 0x249bc4
                    } else {
                        UNLOCK_RVALUE_MUTEX();                         // 0x249c44
                        ::operator delete(reinterpret_cast<void *>(
                            static_cast<uintptr_t>(refAddress)));     // 0x249c48..0x249c4c
                        UNLOCK_RVALUE_MUTEX();                         // 0x249c50 -> 0x249bfc
                        ::operator delete(reinterpret_cast<void *>(
                            static_cast<uintptr_t>(refAddress)));     // 0x249c00..0x249c04
                        UNLOCK_RVALUE_MUTEX();                         // 0x249c08 -> 0x249bc4
                    }
                } else {
                    UNLOCK_RVALUE_MUTEX();                             // 0x249bfc
                    ::operator delete(reinterpret_cast<void *>(
                        static_cast<uintptr_t>(refAddress)));         // 0x249c00..0x249c04
                    UNLOCK_RVALUE_MUTEX();                             // 0x249c08 -> 0x249bc4
                }
            } else {
                UNLOCK_RVALUE_MUTEX();                                 // 0x249bc4
            }
        }
        object_wire::write(destinationAddress, 0x00u, 0u);             // 0x249bc8
    } else if (oldKind == 2u) {                                       // 0x249a58..0x249a80
        releasePredicate = ((rawKind - 1u) & kCleanupKindPredicateMask);
        if (releasePredicate == 0u) {                                // 0x249a60..0x249a70
            FREE_RValue__Pre(reinterpret_cast<RValue *>(
                static_cast<uintptr_t>(destinationAddress)));          // 0x249c54..0x249c58
            object_wire::write(destinationAddress, 0x08u, 0u);         // 0x249a74..0x249a7c
            object_wire::write(destinationAddress, 0x0cu, 5u);         // 0x249a80
        }
    }

    /* Keep the snapshot/write/re-read order. If value aliases the destination,
     * the switch below must observe the post-store source words as the original
     * instructions do; do not lift its reads into these first assignments. */
    inputKindWord = object_wire::read(valueAddress, 0x0cu);             // 0x249a84..0x249a88
    inputAuxiliary = object_wire::read(valueAddress, 0x08u);            // 0x249a8c
    object_wire::write(destinationAddress, 0x00u, 0u);                 // 0x249a90
    object_wire::write(destinationAddress, 0x0cu, inputKindWord);      // 0x249a94
    dispatchKind = object_wire::read(valueAddress, 0x0cu) & 0x00ffffffu; // 0x249a98..0x249aa4
    object_wire::write(destinationAddress, 0x08u, inputAuxiliary);      // 0x249a9c

    /* The ARM ADDLS at 0x249aa8 uses PC+8=0x249ab0; the default branch
     * 0x249aac goes to 0x249b1c. These 15 branch words map kinds 0..14:
     * 0->b28, 1->b88, 2->b5c, 3->b14, 4/5->b1c, 6->b38, 7->b14,
     * 8/9->b1c, 10->b28, 11/12->b1c, 13->b28, 14->b14. */
    switch (dispatchKind) {
    case 0u:                                                           // 0x249ab0 -> 0x249b28
    case 10u:                                                          // 0x249ad8 -> 0x249b28
    case 13u: {                                                        // 0x249ae4 -> 0x249b28
        const uint32_t low = object_wire::read(valueAddress, 0x00u);    // 0x249b28
        const uint32_t high = object_wire::read(valueAddress, 0x04u);   // 0x249b28
        object_wire::write(destinationAddress, 0x00u, low);           // 0x249b2c
        object_wire::write(destinationAddress, 0x04u, high);          // 0x249b2c
        break;
    }
    case 1u: {                                                         // 0x249ab4 -> 0x249b88
        const uint32_t incomingString = object_wire::read(valueAddress, 0x00u); // 0x249b88
        if (incomingString != 0u) {                                   // 0x249b8c..0x249b98
            const uint32_t count = object_wire::read(incomingString, 0x04u);
            object_wire::write(incomingString, 0x04u, count + 1u);
        }
        const uint32_t storeString = object_wire::read(valueAddress, 0x00u); // 0x249b14
        object_wire::write(destinationAddress, 0x00u, storeString);   // 0x249b18
        break;
    }
    case 2u: {                                                         // 0x249ab8 -> 0x249b5c
        const uint32_t incomingArray = object_wire::read(valueAddress, 0x00u); // 0x249b5c
        object_wire::write(destinationAddress, 0x00u, incomingArray);  // 0x249b64
        if (incomingArray != 0u) {                                    // 0x249b60..0x249b84
            const uint32_t backPointer = object_wire::read(incomingArray, 0x08u); // 0x249b6c
            const uint32_t count = object_wire::read(incomingArray, 0x00u); // 0x249b70
            if (backPointer == 0u) {                                  // 0x249b74..0x249b78
                object_wire::write(incomingArray, 0x08u, destinationAddress);
            }
            object_wire::write(incomingArray, 0x00u, count + 1u);      // 0x249b7c..0x249b80
        }
        break;
    }
    case 3u:                                                           // 0x249abc -> 0x249b14
    case 7u:                                                           // 0x249acc -> 0x249b14
    case 14u:                                                          // 0x249ae8 -> 0x249b14
        object_wire::write(destinationAddress, 0x00u,
                           object_wire::read(valueAddress, 0x00u));    // 0x249b14..0x249b18
        break;
    case 6u: {                                                         // 0x249ac8 -> 0x249b38
        object_wire::write(destinationAddress, 0x00u,
                           object_wire::read(valueAddress, 0x00u));    // 0x249b38..0x249b3c
        const uint32_t rootCandidate = object_wire::read(valueAddress, 0x00u); // 0x249b40
        if (rootCandidate != 0u) {                                    // 0x249b44..0x249b48
            YYObjectBase *const contextTop = GetContextStackTop();     // 0x249b4c
            const uint32_t liveCandidate = object_wire::read(
                valueAddress, 0x00u);                                 // 0x249b50
            DeterminePotentialRoot(contextTop, reinterpret_cast<YYObjectBase *>(
                static_cast<uintptr_t>(liveCandidate)));               // 0x249b54
        }
        break;
    }
    case 4u:                                                          // 0x249ac0 -> 0x249b1c
    case 5u:                                                          // 0x249ac4 -> 0x249b1c
    case 8u:                                                          // 0x249ad0 -> 0x249b1c
    case 9u:                                                          // 0x249ad4 -> 0x249b1c
    case 11u:                                                         // 0x249adc -> 0x249b1c
    case 12u:                                                         // 0x249ae0 -> 0x249b1c
    default:                                                          // 0x249aac -> 0x249b1c
        break;
    }
    PopContextStack();                                                 // 0x249b1c / 0x249b30
    PopContextStack();                                                 // 0x249b10 / 0x249b24 tail
}

/* This free declaration carries the original member-function symbol without
 * adding an unproved YYObjectBase method to the shared partial class header. */
extern RValue *YYObjectBaseFindValue(YYObjectBase *, const char *)
    __asm__("_ZN12YYObjectBase9FindValueEPKc"); // 0x196b84

namespace {
constexpr uint32_t kAccessorSetNoProperty = 0x00ffffffu;
constexpr uint32_t kAccessorSetObjectKind = 6u;
constexpr uint32_t kAccessorSetCallableTag = 3u;
constexpr uint32_t kAccessorSetFunctionObjectTag = 2u;

/* Coordinates of the used part of Call_Accessor_Set's original SP frame.
 * The image reserves 0x44 bytes total; bytes +0x40..+0x43 have no read/write
 * in the body. The final C++ candidate preserves the observed offsets, not a
 * complete source-level frame type. */
struct alignas(8) AccessorSetScratch {
    uint32_t vmLocal00;
    uint32_t vmArgc04;
    uint32_t vmArgv08;
    uint32_t vmArg3_0c;
    uint32_t vmArg4_10;
    uint32_t unknown14;
    uint32_t unknown18;
    volatile uint32_t reused1c;
    ObjectValueImage execOutput20;
    ObjectValueImage arguments30;
};
static_assert(offsetof(AccessorSetScratch, reused1c) == 0x1cu,
              "Call_Accessor_Set original shared +1c stack word");
static_assert(offsetof(AccessorSetScratch, execOutput20) == 0x20u,
              "Call_Accessor_Set original VM/callback output image");
static_assert(offsetof(AccessorSetScratch, arguments30) == 0x30u,
              "Call_Accessor_Set original arguments image");
static_assert(sizeof(AccessorSetScratch) == 0x40u,
              "used Call_Accessor_Set SP+0..+3f image");
using AccessorSetDoubleWord = uint64_t __attribute__((may_alias));
using CppBuiltinSetCallback = void (*)(YYObjectBase *, uint32_t, RValue *);

/* The first null +0x04 arm consumes r3 after InternalGetYYVar. That raw
 * caller-saved register is not the returned r0 pointer; capture it explicitly
 * rather than silently substituting the C++ return value for the observed
 * live register. */
inline __attribute__((always_inline)) uint32_t
accessor_set_internal_get_r3(YYObjectBase *object, int index) {
    uint32_t postCallR3;
    __asm__ volatile(
        "mov r0, %[object]\n\t"
        "mov r1, %[index]\n\t"
        "bl _ZN12YYObjectBase16InternalGetYYVarEi\n\t"
        "mov %[post_r3], r3"
        : [post_r3] "=&r"(postCallR3)
        : [object] "r"(object), [index] "r"(index)
        : "r0", "r1", "r2", "r3", "r12", "lr", "cc", "memory");
    return postCallR3;
}
} // namespace

/* @0x24931c..0x24958c (157 words; five final words are the literal pool).
 * ABI return spelling is not encoded by this symbol; JS_Object_Put discards
 * r0. The local candidate uses void and assigns no return-status meaning.
 * All object/value fields below are raw +0xNN observations, not complete
 * YYObjectBase/RValue declarations. */
void Call_Accessor_Set(YYObjectBase *context, RValue *assignedValue,
                       RValue *accessorValue) {
    AccessorSetScratch scratch;
    const uint32_t scratchAddress = object_wire::address(&scratch);
    uint32_t accessorValueAddress = object_wire::address(accessorValue);

    /* 0x24931c..0x249350: mask accessorValue.kind to 24 bits; only kind 6
     * proceeds. Original SP+0x2c is initialized to 5 before that early gate;
     * the other words of SP+0x20 remain untouched until a callee writes them. */
    const uint32_t accessorKind =
        object_wire::read(accessorValueAddress, 0x0cu) & 0x00ffffffu;
    object_wire::write(scratchAddress, 0x2cu, 5u);                    // 0x249344
    if (accessorKind != kAccessorSetObjectKind) {                     // 0x249330
        return;                                                        // 0x24934c..0x249350
    }

    /* 0x249354..0x2493a4: accessorValue.low is treated as a raw object
     * address; require its +0x48 word to equal 2. The +0x04 slot-base read is
     * performed once here, and InternalGetYYVar(1)'s original r2 preservation
     * through SP+0x1c is kept explicit. */
    const uint32_t accessorObjectAddress =
        object_wire::read(accessorValueAddress, 0x00u);                // 0x249354
    if (object_wire::read(accessorObjectAddress, 0x48u) !=
        kAccessorSetFunctionObjectTag) {                              // 0x249358..0x249360
        return;                                                        // 0x24934c
    }

    const uint32_t firstVariablesAddress =
        object_wire::read(accessorObjectAddress, 0x04u);                // 0x249364
    uint32_t firstSetSlotAddress;
    if (firstVariablesAddress == 0u) {                                // 0x249368
        scratch.reused1c = accessorValueAddress;                       // 0x249514 str r2,[sp,#0x1c]
        const uint32_t postCallR3 = accessor_set_internal_get_r3(
            reinterpret_cast<YYObjectBase *>(
                static_cast<uintptr_t>(accessorObjectAddress)), 1);    // 0x24950c..0x249518
        accessorValueAddress = scratch.reused1c;                       // 0x24951c reload r2
        firstSetSlotAddress = postCallR3 + 0x10u;                      // 0x249370 via live r3
    } else {
        firstSetSlotAddress = firstVariablesAddress + 0x10u;           // 0x249370
    }
    if (object_wire::read(firstSetSlotAddress, 0x0cu) ==
        kAccessorSetNoProperty) {                                      // 0x249374..0x249388
        object_wire::write(accessorValueAddress, 0x0cu, 5u);           // 0x249384
        return;
    }

    /* 0x24938c..0x2493a8: independently re-read accessorObject+0x04. The
     * second lookup is not folded into the first one. */
    const uint32_t secondVariablesAddress =
        object_wire::read(accessorObjectAddress, 0x04u);                // 0x24938c
    uint32_t setSlotValueAddress;
    if (secondVariablesAddress == 0u) {                               // 0x249390
        RValue *const secondSetSlot =
            reinterpret_cast<YYObjectBase *>(
                static_cast<uintptr_t>(accessorObjectAddress))
                ->InternalGetYYVar(1);                                 // 0x249524..0x24952c
        setSlotValueAddress = object_wire::address(secondSetSlot);
    } else {
        setSlotValueAddress = secondVariablesAddress + 0x10u;          // 0x249398
    }
    const uint32_t functionObjectAddress =
        object_wire::read(setSlotValueAddress, 0x00u);                  // 0x24939c
    if (functionObjectAddress == 0u) {                                 // 0x2493a0
        return;                                                        // 0x24934c
    }

    const uint32_t scriptAddress =
        object_wire::read(functionObjectAddress, 0x64u);                // 0x2493a8
    if (scriptAddress != 0u) {                                         // 0x2493ac..0x2493b0
        /* 0x2493b4..0x2493e4: g_nLocalVariables feeds the real local-stack
         * allocator. The returned object's +0x0c is conditionally copied from
         * functionObject+0x6c when its +0x78 word is exactly 6. */
        YYObjectBase *const local = YYAllocLocalStackNew(g_nLocalVariables); // 0x2493c8
        const uint32_t localAddress = object_wire::address(local);

        /* Original strd r4,r5 at SP+0x30 writes the low/high pair together;
         * auxiliary and kind are then stored separately and in this order. */
        *reinterpret_cast<volatile AccessorSetDoubleWord *>(
            static_cast<uintptr_t>(scratchAddress + 0x30u)) = 0u;      // 0x2493d4
        if (object_wire::read(functionObjectAddress, 0x78u) == 6u) {   // 0x2493d8
            object_wire::write(localAddress, 0x0cu,
                               object_wire::read(functionObjectAddress, 0x6cu)); // 0x2493dc..0x2493e4
        }
        object_wire::write(scratchAddress, 0x3cu,
                           kAccessorSetNoProperty);                    // 0x2493f0
        object_wire::write(scratchAddress, 0x38u, 0u);                 // 0x2493f4

        /* Preserve the +1c store/reload around GetCode and the separate later
         * live script+8 reads. GetCode's result is only used for bit 0 here. */
        scratch.reused1c = 0u;                                         // 0x2493f8
        CCode *const codeForArguments =
            reinterpret_cast<CScript *>(
                static_cast<uintptr_t>(scriptAddress))->GetCode();    // 0x2493fc
        const uint32_t argumentsFlagWord = scratch.reused1c;           // 0x249400
        if ((object_wire::read(object_wire::address(codeForArguments),
                                0x78u) & 1u) != 0u) {                 // 0x249404..0x24940c
            CreateArgumentsObject(
                *reinterpret_cast<RValue *>(
                    static_cast<uintptr_t>(scratchAddress + 0x30u)),
                reinterpret_cast<YYObjectBase *>(
                    static_cast<uintptr_t>(functionObjectAddress)),
                1, assignedValue, argumentsFlagWord != 0u);            // 0x2494c4..0x2494d8
        }

        /* g_bProfile and script+8 are live reads at their separate original
         * sites. Profiling pushes (kind=1, CCode+0x60) before context push. */
        if (g_bProfile != 0u) {                                        // 0x249410..0x249420
            const uint32_t codeForProfiler =
                object_wire::read(scriptAddress, 0x08u);                // 0x2494f8
            g_Profiler.Push(1, static_cast<int32_t>(
                object_wire::read(codeForProfiler, 0x60u)));            // 0x249500
        }

        PushContextStack(context);                                     // 0x249428
        const uint32_t argumentsLowWord =
            object_wire::read(scratchAddress, 0x30u);                   // 0x24942c
        const uint32_t codeForExec =
            object_wire::read(scriptAddress, 0x08u);                     // 0x249430
        VM::Exec(reinterpret_cast<CCode *>(
                     static_cast<uintptr_t>(codeForExec)),
                 context, context,
                 reinterpret_cast<RValue *>(
                     static_cast<uintptr_t>(scratchAddress + 0x20u)),
                 local, 1, assignedValue, 0,
                 reinterpret_cast<YYObjectBase *>(
                     static_cast<uintptr_t>(argumentsLowWord)));        // 0x249434..0x24945c
        PopContextStack();                                             // 0x249460

        /* The profile byte is read again after VM::Exec; do not reuse the
         * pre-call gate. Then call GetCode again and free local only when the
         * post-call +0x78 bit 1 is clear. */
        if (g_bProfile != 0u) {                                        // 0x249464..0x24946c
            g_Profiler.Pop();                                           // 0x2494e8
        }
        CCode *const codeAfterExec =
            reinterpret_cast<CScript *>(
                static_cast<uintptr_t>(scriptAddress))->GetCode();    // 0x249470
        if ((object_wire::read(object_wire::address(codeAfterExec),
                                0x78u) & 2u) == 0u) {                 // 0x249478..0x249480
            YYObjectBase::Free(local);                                 // 0x249488
        }
        return;
    }

    /* 0x249490..0x2494c0: native script callback at functionObject+0x68.
     * Push/pop surround the one indirect call; r0 is the SP+0x20 image whose
     * kind word was initialized to 5, while low/high/aux remain untouched. */
    const uint32_t nativeCallbackAddress =
        object_wire::read(functionObjectAddress, 0x68u);                // 0x249490
    if (nativeCallbackAddress != 0u) {                                 // 0x249494
        PushContextStack(context);                                     // 0x2494a0
        const NativeScriptCallback callback =
            reinterpret_cast<NativeScriptCallback>(
                static_cast<uintptr_t>(nativeCallbackAddress));
        callback(reinterpret_cast<RValue *>(
                     static_cast<uintptr_t>(scratchAddress + 0x20u)),
                 context, context, 1, assignedValue);                  // 0x2494a4..0x2494b8 blx r4
        PopContextStack();                                             // 0x2494bc
        return;
    }

    /* 0x249534..0x249578: if the native callback is null, FindValue searches
     * the raw function object for the exact special key. Only a returned
     * value whose full +0x0c word is 3 supplies the indirect target. */
    RValue *const cppBuiltin = YYObjectBaseFindValue(
        reinterpret_cast<YYObjectBase *>(
            static_cast<uintptr_t>(functionObjectAddress)),
        "[[Call_Cpp_Builtin]]");                                      // 0x249540
    if (cppBuiltin == nullptr ||
        object_wire::read(object_wire::address(cppBuiltin), 0x0cu) !=
            kAccessorSetCallableTag) {                                // 0x249544..0x249554
        return;
    }
    const uint32_t cppBuiltinTarget =
        object_wire::read(object_wire::address(cppBuiltin), 0x00u);     // 0x24955c
    PushContextStack(context);                                         // 0x249560
    const CppBuiltinSetCallback callback =
        reinterpret_cast<CppBuiltinSetCallback>(
            static_cast<uintptr_t>(cppBuiltinTarget));
    callback(context, nativeCallbackAddress, assignedValue);           // 0x249564..0x249570 blx r5; r1 remains zero
    PopContextStack();                                                 // 0x249574
}

/* @0x24f118..0x24f2b0 (102 words; final three words are literal data).
 * The complete dynsym spelling is _Z13JS_Object_PutP12YYObjectBaseP6RValuePKcb.
 * Object/RValue fields remain raw wire observations; no source field names,
 * complete class layout, ownership contract, or return value is claimed.
 */
void JS_Object_Put(YYObjectBase *object, RValue *assignedValue,
                   const char *name, bool statusFlag) {
    const uint32_t objectAddress = object_wire::address(object);
    const uint32_t assignedAddress = object_wire::address(assignedValue);

    /* 0x24f134..0x24f14c: CanPut false is silent for a zero flag, but a
     * nonzero flag calls the exact error string before returning. */
    if (JS_CanPut(object, name) == 0u) {                              // 0x24f134
        if (statusFlag) {
            JSThrowTypeError(": illegal pointer use");                // 0x24f200
        }
        return;                                                        // 0x24f148..0x24f14c
    }

    /* 0x24f150..0x24f180: initialize the local descriptor image in the
     * observed order, then let JS_GetOwnProperty fill or preserve its words. */
    ObjectValueImage descriptor;
    const uint32_t descriptorAddress = object_wire::address(&descriptor);
    object_wire::write(descriptorAddress, 0x08u, 0u);                  // 0x24f164
    object_wire::write(descriptorAddress, 0x0cu, 0x00ffffffu);         // 0x24f168
    object_wire::write(descriptorAddress, 0x00u, 0u);                  // 0x24f174
    object_wire::write(descriptorAddress, 0x04u, 0u);                  // 0x24f174
    JS_GetOwnProperty(object, reinterpret_cast<RValue *>(&descriptor), name); // 0x24f178

    if (JS_IsDataDescriptor(reinterpret_cast<RValue *>(&descriptor)) != 0u) { // 0x24f180
        /* Snapshot all four incoming words before writing the temporary image.
         * The object+0x40 word and descriptor+0x08 are then read once each,
         * and the latter replaces the copied auxiliary word as at 0x24f1b8. */
        const uint32_t low = object_wire::read(assignedAddress, 0x00u); // 0x24f18c
        const uint32_t high = object_wire::read(assignedAddress, 0x04u); // 0x24f194
        const uint32_t auxiliary = object_wire::read(assignedAddress, 0x08u); // 0x24f198
        const uint32_t kind = object_wire::read(assignedAddress, 0x0cu); // 0x24f1a0
        const uint32_t objectStringAddress = object_wire::read(objectAddress, 0x40u); // 0x24f1a4
        const uint32_t descriptorAuxiliary =
            object_wire::read(descriptorAddress, 0x08u);                // 0x24f1a8

        ObjectValueImage storedValue;
        const uint32_t storedValueAddress = object_wire::address(&storedValue);
        object_wire::write(storedValueAddress, 0x00u, low);             // 0x24f1ac
        object_wire::write(storedValueAddress, 0x04u, high);            // 0x24f1ac
        object_wire::write(storedValueAddress, 0x08u, auxiliary);       // 0x24f1ac
        object_wire::write(storedValueAddress, 0x0cu, kind);            // 0x24f1ac
        object_wire::write(storedValueAddress, 0x08u, descriptorAuxiliary); // 0x24f1b8

        const char *const objectString = reinterpret_cast<const char *>(
            static_cast<uintptr_t>(objectStringAddress));
        if (strcmp(objectString, ": undefined value") == 0) {          // 0x24f1c0..0x24f1c8
            JS_Array_Put(object, reinterpret_cast<RValue *>(&storedValue), name); // 0x24f29c
            return;
        }
        if (strcmp(objectString, ": illegal pointer use") == 0) {     // 0x24f1d8..0x24f1e4
            JS_Array_Put(object, reinterpret_cast<RValue *>(&storedValue), name); // 0x24f29c
            return;
        }
        JS_Argument_Put(object, reinterpret_cast<RValue *>(&storedValue), name); // 0x24f1f0
        return;
    }

    /* 0x24f20c..0x24f220: non-data descriptors are fetched again through the
     * full property lookup before the accessor predicate is tested. */
    JS_GetProperty(object, reinterpret_cast<RValue *>(&descriptor), name); // 0x24f218
    if (JS_IsAccessorDescriptor(reinterpret_cast<RValue *>(&descriptor)) != 0u) { // 0x24f220
        Call_Accessor_Set(object, assignedValue,
                          reinterpret_cast<RValue *>(&descriptor));    // 0x24f238
        return;
    }

    /* 0x24f240..0x24f278: copy the original value image, replace its +0x08
     * word by 7, then call JS_DefineOwnProperty with the incoming bool. */
    const uint32_t low = object_wire::read(assignedAddress, 0x00u);     // 0x24f240
    const uint32_t high = object_wire::read(assignedAddress, 0x04u);    // 0x24f248
    const uint32_t auxiliary = object_wire::read(assignedAddress, 0x08u); // 0x24f250
    const uint32_t kind = object_wire::read(assignedAddress, 0x0cu);    // 0x24f258
    ObjectValueImage storedValue;
    const uint32_t storedValueAddress = object_wire::address(&storedValue);
    object_wire::write(storedValueAddress, 0x00u, low);                 // 0x24f25c
    object_wire::write(storedValueAddress, 0x04u, high);                // 0x24f25c
    object_wire::write(storedValueAddress, 0x08u, auxiliary);           // 0x24f25c
    object_wire::write(storedValueAddress, 0x0cu, kind);                // 0x24f25c
    object_wire::write(storedValueAddress, 0x08u, 7u);                  // 0x24f270
    JS_DefineOwnProperty(object, name,
                         reinterpret_cast<RValue *>(&storedValue), statusFlag); // 0x24f274
}

/* Four separate global ABI entries from YYObjectBase::Add's overload family.
 * The shared partial class is not extended here: the three undeclared overloads
 * and the RValue-reference entry spell the implicit receiver explicitly and
 * bind their exact Itanium symbols. No complete class layout is claimed. */
namespace {
constexpr uint32_t kAddCleanupMask = 0x00fffffcu;
using AddRawWord = uint32_t __attribute__((may_alias));

inline __attribute__((always_inline)) void addReleaseOldValue(RValue *slot) {
    const uint32_t rawKind = object_wire::read(object_wire::address(slot), 0x0cu);
    if (((rawKind - 1u) & kAddCleanupMask) == 0u) {
        FREE_RValue__Pre(slot);
    }
}
inline __attribute__((always_inline)) void addWriteWord(uint32_t address,
                                                         uint32_t value) {
    *reinterpret_cast<volatile AddRawWord *>(static_cast<uintptr_t>(address)) = value;
}
inline __attribute__((always_inline)) void addReleaseRefPayload(uint32_t refAddress) {
    const uint32_t payloadAddress = object_wire::read(refAddress, 0x00u);
    YYFree(reinterpret_cast<const void *>(static_cast<uintptr_t>(payloadAddress)));
    object_wire::write(refAddress, 0x00u, 0u);
    object_wire::write(refAddress, 0x08u, 0u);
}

inline __attribute__((always_inline)) void addReleaseStringValue(RValue *slot) {
    const uint32_t slotAddress = object_wire::address(slot);
    const uint32_t refAddress = object_wire::read(slotAddress, 0x00u);
    if (refAddress == 0u) {
        object_wire::write(slotAddress, 0x00u, 0u);                  // 0x199ca8
        return;
    }

    LOCK_RVALUE_MUTEX();                                            // 0x199c8c
    uint32_t refCount = object_wire::read(refAddress, 0x04u) - 1u; // 0x199c90..94
    object_wire::write(refAddress, 0x04u, refCount);               // 0x199c98
    if (refCount == 0u) {
        addReleaseRefPayload(refAddress);                            // 0x199d1c..28
        LOCK_RVALUE_MUTEX();                                         // 0x199d2c
        refCount = object_wire::read(refAddress, 0x04u) - 1u;       // 0x199d30..34
        object_wire::write(refAddress, 0x04u, refCount);            // 0x199d38
        if (refCount == 0u) {
            addReleaseRefPayload(refAddress);                        // 0x199d60..6c
            LOCK_RVALUE_MUTEX();                                     // 0x199d70
            refCount = object_wire::read(refAddress, 0x04u) - 1u;   // 0x199d74..78
            object_wire::write(refAddress, 0x04u, refCount);        // 0x199d7c
            if (refCount == 0u) {
                addReleaseRefPayload(refAddress);                    // 0x199d98..da4
                LOCK_RVALUE_MUTEX();                                 // 0x199da8
                refCount = object_wire::read(refAddress, 0x04u) - 1u; // 0x199dac..b0
                object_wire::write(refAddress, 0x04u, refCount);    // 0x199db4
                if (refCount == 0u) {
                    addReleaseRefPayload(refAddress);                // 0x199dd0..e0
                    reinterpret_cast<_RefThing<const char *> *>(
                        static_cast<uintptr_t>(refAddress))->dec();  // 0x199de4
                    ::operator delete(reinterpret_cast<void *>(
                        static_cast<uintptr_t>(refAddress)));        // 0x199dec
                }
                UNLOCK_RVALUE_MUTEX();                               // 0x199dc0
                ::operator delete(reinterpret_cast<void *>(
                    static_cast<uintptr_t>(refAddress)));            // 0x199dc8
            }
            UNLOCK_RVALUE_MUTEX();                                   // 0x199d88
            ::operator delete(reinterpret_cast<void *>(
                static_cast<uintptr_t>(refAddress)));                // 0x199d90
        }
        UNLOCK_RVALUE_MUTEX();                                       // 0x199d44
        ::operator delete(reinterpret_cast<void *>(
            static_cast<uintptr_t>(refAddress)));                    // 0x199d4c
        UNLOCK_RVALUE_MUTEX();                                       // 0x199ca4, shared release-chain exit
    } else {
        UNLOCK_RVALUE_MUTEX();                                       // 0x199ca4
    }
    object_wire::write(slotAddress, 0x00u, 0u);                      // 0x199cac
}
}

extern "C" RValue *YYObjectBaseFindOrAllocValue(YYObjectBase *, const char *)
    __asm__("_ZN12YYObjectBase16FindOrAllocValueEPKc");

extern "C" void YYObjectBaseAddRValueReference(YYObjectBase *, const char *, RValue &, int)
    __asm__("_ZN12YYObjectBase3AddEPKcR6RValuei");
extern "C" void YYObjectBaseAddRValueReference(YYObjectBase *self, const char *name,
                                                RValue &value, int attributes) {
    if (self->IsExtensible() == 0u) {                                // 0x199b98..9c
        return;
    }
    RValue *const slot = YYObjectBaseFindOrAllocValue(self, name);  // 0x199bac
    const uint32_t slotAddress = object_wire::address(slot);
    PushContextStack(self);                                          // 0x199bb8

    const uint32_t previousKind =
        object_wire::read(slotAddress, 0x0cu) & 0x00ffffffu;         // 0x199bbc..c4
    if (previousKind == 1u) {
        addReleaseStringValue(slot);                                  // 0x199c80..0x199df0
    } else if (previousKind == 2u) {
        const uint32_t rawKind = object_wire::read(slotAddress, 0x0cu);
        if (((rawKind - 1u) & kAddCleanupMask) == 0u) {               // 0x199bd4..e4
            FREE_RValue__Pre(slot);                                   // 0x199d58
            object_wire::write(slotAddress, 0x08u, 0u);               // 0x199bf0
            object_wire::write(slotAddress, 0x0cu, 5u);               // 0x199bf4
        }
    }

    const uint32_t valueAddress = object_wire::address(&value);       // RValue& is an ABI pointer
    const uint32_t originalKind = object_wire::read(valueAddress, 0x0cu); // 0x199bf8
    const uint32_t originalAuxiliary = object_wire::read(valueAddress, 0x08u); // 0x199c00
    object_wire::write(slotAddress, 0x00u, 0u);                       // 0x199c04
    object_wire::write(slotAddress, 0x0cu, originalKind);             // 0x199c08
    const uint32_t dispatchKind =
        object_wire::read(valueAddress, 0x0cu) & 0x00ffffffu;         // 0x199c0c..14 live reread
    object_wire::write(slotAddress, 0x08u, originalAuxiliary);        // 0x199c10

    switch (dispatchKind) {                                           // 0x199c18..5c branch table
    case 0u:
    case 10u:
    case 13u: {
        const uint32_t low = object_wire::read(valueAddress, 0x00u);  // 0x199c74
        const uint32_t high = object_wire::read(valueAddress, 0x04u);
        object_wire::write(slotAddress, 0x00u, low);                  // 0x199c78
        object_wire::write(slotAddress, 0x04u, high);
        break;
    }
    case 1u: {
        uint32_t refAddress = object_wire::read(valueAddress, 0x00u); // 0x199cd8
        if (refAddress != 0u) {
            const uint32_t refCount = object_wire::read(refAddress, 0x04u) + 1u;
            object_wire::write(refAddress, 0x04u, refCount);          // 0x199ce0..e8
        }
        refAddress = object_wire::read(valueAddress, 0x00u);          // 0x199cbc live reread
        object_wire::write(slotAddress, 0x00u, refAddress);           // 0x199c64
        break;
    }
    case 2u: {
        const uint32_t arrayAddress = object_wire::read(valueAddress, 0x00u); // 0x199cf0
        object_wire::write(slotAddress, 0x00u, arrayAddress);          // 0x199cf8
        if (arrayAddress != 0u) {
            const uint32_t backPointer = object_wire::read(arrayAddress, 0x08u); // 0x199d00
            const uint32_t count = object_wire::read(arrayAddress, 0x00u); // 0x199d04
            if (backPointer == 0u) {
                object_wire::write(arrayAddress, 0x08u, slotAddress); // 0x199d0c
            }
            object_wire::write(arrayAddress, 0x00u, count + 1u);      // 0x199d10..14
        }
        break;
    }
    case 3u:
    case 7u:
    case 14u:
        object_wire::write(slotAddress, 0x00u,
                           object_wire::read(valueAddress, 0x00u));    // 0x199c60..64
        break;
    case 6u: {
        object_wire::write(slotAddress, 0x00u,
                           object_wire::read(valueAddress, 0x00u));    // 0x199cb4..b8
        if (object_wire::read(valueAddress, 0x00u) != 0u) {           // 0x199cbc..c4 reread
            YYObjectBase *const contextTop = GetContextStackTop();    // 0x199cc8
            const uint32_t liveValueAddress = object_wire::read(valueAddress, 0x00u); // 0x199ccc
            DeterminePotentialRoot(
                contextTop,
                reinterpret_cast<YYObjectBase *>(
                    static_cast<uintptr_t>(liveValueAddress)));       // 0x199cd0
        }
        break;
    }
    default:
        break;
    }

    PopContextStack();                                                // 0x199c68
    object_wire::write(slotAddress, 0x08u,
                       static_cast<uint32_t>(attributes));            // 0x199c6c
}

extern "C" void YYObjectBaseAddObject(YYObjectBase *, const char *, YYObjectBase *, int)
    __asm__("_ZN12YYObjectBase3AddEPKcPS_i");
extern "C" void YYObjectBaseAddObject(YYObjectBase *self, const char *name,
                                      YYObjectBase *value, int attributes) {
    if (self->IsExtensible() == 0u) {                                // 0x199480..84
        return;
    }
    RValue *const slot = YYObjectBaseFindOrAllocValue(self, name);   // 0x199494
    addReleaseOldValue(slot);                                        // 0x199498..0x1994d8
    const uint32_t slotAddress = object_wire::address(slot);
    object_wire::write(slotAddress, 0x00u, object_wire::address(value)); // 0x1994b8
    object_wire::write(slotAddress, 0x08u, static_cast<uint32_t>(attributes)); // 0x1994c0
    object_wire::write(slotAddress, 0x0cu, 6u);                       // 0x1994c8
    DeterminePotentialRoot(self, value);                             // 0x1994d0 tail branch
}

extern "C" void YYObjectBaseAddBoolean(YYObjectBase *, const char *, bool, int)
    __asm__("_ZN12YYObjectBase3AddEPKcbi");
extern "C" void YYObjectBaseAddBoolean(YYObjectBase *self, const char *name,
                                       bool value, int attributes) {
    if (self->IsExtensible() == 0u) {                                // 0x1998f4..f8
        return;
    }
    RValue *const slot = YYObjectBaseFindOrAllocValue(self, name);   // 0x199908
    addReleaseOldValue(slot);                                        // 0x19990c..0x19995c
    const uint32_t slotAddress = object_wire::address(slot);
    object_wire::write(slotAddress, 0x00u, 0u);                       // 0x199930
    const uint32_t high = value ? 0x3ff00000u : 0u;                  // 0x199928..48
    object_wire::write(slotAddress, 0x00u, 0u);                       // 0x199948
    object_wire::write(slotAddress, 0x04u, high);                     // 0x19994c
    object_wire::write(slotAddress, 0x08u, static_cast<uint32_t>(attributes)); // 0x19994c
    object_wire::write(slotAddress, 0x0cu, 13u);                      // 0x199950
}

extern "C" void YYObjectBaseAddInteger(YYObjectBase *, const char *, int, int)
    __asm__("_ZN12YYObjectBase3AddEPKcii");
extern "C" void YYObjectBaseAddInteger(YYObjectBase *self, const char *name,
                                       int value, int attributes) {
    if (self->IsExtensible() == 0u) {                                // 0x199974..78
        return;
    }
    RValue *const slot = YYObjectBaseFindOrAllocValue(self, name);   // 0x199988
    addReleaseOldValue(slot);                                        // 0x19998c..0x1999cc
    const uint32_t slotAddress = object_wire::address(slot);
    uint32_t numericLow;
    uint32_t numericHigh;
    __asm__ volatile("vmov s15, %0" : : "r"(value) : "d7", "memory"); // 0x1999a8
    addWriteWord(slotAddress + 0x08u, static_cast<uint32_t>(attributes)); // 0x1999b0
    __asm__ volatile(
        "vcvt.f64.s32 d7, s15\n\t"
        "vmov %0, %1, d7"
        : "=&r"(numericLow), "=&r"(numericHigh)
        :
        : "d7", "memory");                                      // 0x1999b4..bc
    addWriteWord(slotAddress + 0x0cu, 0u);                           // 0x1999b8
    addWriteWord(slotAddress, numericLow);                           // 0x1999c0
    addWriteWord(slotAddress + 0x04u, numericHigh);                  // 0x1999c0
}

/* YYError's original variadic bridge is ARM32 AAPCS-base, not LP64. For
 * entry SP S, target va_start exposes the saved core argument words at
 * S-12/r1, S-8/r2, S-4/r3, then the caller's first stack argument at S; r0
 * remains the named format pointer. The target va_list cursor traverses that
 * contiguous word stream. This is a target builtin contract, not host va_list
 * layout. */
extern "C" int vsprintf(char *, const char *, __builtin_va_list);
extern "C" volatile uint8_t Code_Error_Occured;
extern "C" volatile uint8_t g_fSuppressErrors;
extern "C" volatile uint8_t g_bLaunchedFromPlayer;
extern "C" volatile uint32_t __stack_chk_guard;
extern "C" void exit(int) __attribute__((noreturn));
extern "C" void __stack_chk_fail(void) __attribute__((noreturn));
extern void Error_Show_Action(const char *, bool); // _Z17Error_Show_ActionPKcb @0xecf70
extern void YYGML_game_end();                    // _Z14YYGML_game_endv @0x10c320

void YYError(const char *format, ...) {
    char message[1024];
    const uint32_t savedCanary = __stack_chk_guard;                  // 0xd54a8
    Code_Error_Occured = 1u;                                         // 0xd54c8

    if (g_fSuppressErrors == 0u) {                                    // 0xd54b0..b8
        __builtin_va_list arguments;
        __builtin_va_start(arguments, format);
        vsprintf(message, format, arguments);                        // 0xd5508
        __builtin_va_end(arguments);

        if (g_fSuppressErrors == 0u) {                                // 0xd550c..14
            Error_Show_Action(message, true);                         // 0xd5520
            if (g_bLaunchedFromPlayer == 0u) {                        // 0xd552c..34
                exit(1);                                              // 0xd5548
            }
            YYGML_game_end();                                         // 0xd5538
        }
    }

    if (__stack_chk_guard != savedCanary) {                           // 0xd54d0..d8, 0xd5530..40
        __stack_chk_fail();                                            // 0xd5540
    }
}

/* @0x247904..0x247c68 (217 words; last word is the path literal at 0x247c64).
 * The array capacity/count, slot array, and RValue fields are raw observations.
 * Keep the three independent capacity/count reads and the original ordering of
 * growth, hole-tag writes, old-value release, copy, kind dispatch, and the final
 * +0x08 write. This candidate does not claim a complete array or object type.
 */
extern "C" uint32_t JSArraySetArrayEntry(YYObjectBase *arrayObject,
                                         uint32_t index,
                                         RValue *assignedValue) {
    constexpr uint32_t kNoPropertyKind = 0x00ffffffu;
    constexpr uint32_t kCleanupMask = 0x00fffffcu;
    const uint32_t arrayObjectAddress = object_wire::address(arrayObject);

    PushContextStack(arrayObject);                                    // 0x247918
    uint32_t capacity = object_wire::read(arrayObjectAddress, 0x2cu); // 0x24791c
    uint32_t storageAddress = 0u;
    uint32_t count = 0u;
    bool updateCount = false;
    bool continueToStore = true;

    if (capacity <= index) {                                          // 0x247920..0x247924
        capacity = (capacity + (capacity << 1u)) >> 1u;               // 0x247a64/0x247a74
        if (index >= capacity) {                                      // 0x247a7c..0x247a84
            capacity = index + 1u;
        }

        /* The allocator receives the live +0x04 word, byte size, exact path,
         * line 74, and false fifth argument. It returns the base used for the
         * newly initialized kind words and is also published at +0x04. */
        const uint32_t oldStorageAddress =
            object_wire::read(arrayObjectAddress, 0x04u);             // 0x247a6c
        void *const resizedStorage = MemoryManager::ReAlloc(
            reinterpret_cast<void *>(static_cast<uintptr_t>(oldStorageAddress)),
            capacity << 4u,
            "jni/../jni/yoyo/../../../Platform/MemoryManager.h", 74, false); // 0x247a90
        storageAddress = object_wire::address(resizedStorage);
        object_wire::write(arrayObjectAddress, 0x04u, storageAddress); // 0x247a94..0x247a98
        if (storageAddress == 0u) {                                   // 0x247a94..0x247a9c
            continueToStore = false;                                   // shared pop/return at 0x247a54
        } else {
            const uint32_t oldCapacity =
                object_wire::read(arrayObjectAddress, 0x2cu);          // 0x247aa0
            uint32_t remainingSlots = capacity - oldCapacity;          // 0x247aa4
            uint32_t slotCursor = storageAddress + (oldCapacity << 4u); // 0x247aa8
            if (remainingSlots != 0u) {
                do {
                    object_wire::write(slotCursor, 0x0cu,
                                       kNoPropertyKind);                // 0x247aac..0x247abc
                    slotCursor += 0x10u;
                    remainingSlots -= 1u;
                } while (remainingSlots != 0u);                        // 0x247ab4..0x247ac0
            }

            count = object_wire::read(arrayObjectAddress, 0x24u);       // 0x247ac4
            object_wire::write(arrayObjectAddress, 0x2cu, capacity);   // 0x247ac8
            if (index >= count) {
                const uint32_t liveCapacity =
                    object_wire::read(arrayObjectAddress, 0x2cu);      // 0x247940 after 0x247ad4
                updateCount = index < liveCapacity;                    // 0x247944..0x247948
            }
        }
    } else {
        storageAddress = object_wire::read(arrayObjectAddress, 0x04u); // 0x247928
        if (storageAddress == 0u) {                                   // 0x24792c..0x247930
            continueToStore = false;                                   // shared pop/return at 0x247a54
        } else {
            count = object_wire::read(arrayObjectAddress, 0x24u);       // 0x247934
            if (index >= count) {
                const uint32_t liveCapacity =
                    object_wire::read(arrayObjectAddress, 0x2cu);      // 0x247940
                updateCount = index < liveCapacity;                    // 0x247944..0x247948
            }
        }
    }

    if (continueToStore) {
        if (updateCount) {
            uint32_t missing = index - count;                          // 0x24794c
            uint32_t holeCursor = storageAddress + (count << 4u);     // 0x247950
            if (missing > 1u) {                                       // 0x247954..0x247960
                do {
                    const uint32_t oldKind =
                        object_wire::read(holeCursor, 0x0cu);           // 0x247964
                    missing -= 1u;                                    // 0x247968
                    holeCursor += 0x10u;                              // 0x24796c
                    if (oldKind == kNoPropertyKind) {                 // 0x247970
                        object_wire::write(holeCursor - 4u, 0u, 5u);   // 0x247974
                    }
                } while (missing != 1u);                              // 0x247978..0x24797c
            }
            object_wire::write(arrayObjectAddress, 0x24u, index + 1u); // 0x247980..0x247984
        }

        const uint32_t slotAddress = storageAddress + (index << 4u);    // 0x247988..0x24798c
        RValue *const slot = reinterpret_cast<RValue *>(
            static_cast<uintptr_t>(slotAddress));
        const uint32_t oldRawKind = object_wire::read(slotAddress, 0x0cu); // 0x247990
        const uint32_t oldKind = oldRawKind & 0x00ffffffu;             // 0x247994
        if (oldKind == 1u) {                                           // 0x247998..0x24799c
            addReleaseStringValue(slot);                               // 0x247ad8..0x247b08
        } else if (oldKind == 2u) {                                    // 0x2479a0
            const uint32_t releasePredicate =
                (oldRawKind - 1u) & kCleanupMask;                       // 0x2479a8..0x2479b0
            if (releasePredicate == 0u) {                              // 0x2479b4..0x2479b8
                FREE_RValue__Pre(slot);                                // 0x247bb8
                object_wire::write(slotAddress, 0x08u, 0u);            // 0x2479c4
                object_wire::write(slotAddress, 0x0cu, 5u);            // 0x2479c8
            }
        }

        const uint32_t assignedAddress = object_wire::address(assignedValue);
        const uint32_t copiedKind =
            object_wire::read(assignedAddress, 0x0cu);                 // 0x2479cc
        const uint32_t copiedAuxiliary =
            object_wire::read(assignedAddress, 0x08u);                 // 0x2479d4
        object_wire::write(slotAddress, 0x00u, 0u);                     // 0x2479d8
        object_wire::write(slotAddress, 0x0cu, copiedKind);             // 0x2479dc
        const uint32_t dispatchKind =
            object_wire::read(assignedAddress, 0x0cu) & 0x00ffffffu;    // 0x2479e0..0x2479e8 live reread
        object_wire::write(slotAddress, 0x08u, copiedAuxiliary);       // 0x2479e4

        switch (dispatchKind) {                                        // 0x2479ec..0x247a30 branch table
        case 0u:
        case 10u:
        case 13u: {
            const uint32_t low = object_wire::read(assignedAddress, 0x00u); // 0x247b0c ldm r7,{r2,r3}
            const uint32_t high = object_wire::read(assignedAddress, 0x04u);
            object_wire::write(slotAddress, 0x00u, low);               // 0x247b10 stm r5,{r2,r3}
            object_wire::write(slotAddress, 0x04u, high);
            break;
        }
        case 1u: {
            const uint32_t incomingString =
                object_wire::read(assignedAddress, 0x00u);              // 0x247b68
            if (incomingString != 0u) {                                // 0x247b6c..0x247b78; tail 0x247b7c
                const uint32_t refs = object_wire::read(incomingString, 0x04u);
                object_wire::write(incomingString, 0x04u, refs + 1u);
            }
            object_wire::write(slotAddress, 0x00u, incomingString);    // 0x247b7c -> common 0x247a38 store
            break;
        }
        case 2u: {
            const uint32_t incomingArray =
                object_wire::read(assignedAddress, 0x00u);              // 0x247b3c
            object_wire::write(slotAddress, 0x00u, incomingArray);       // 0x247b44
            if (incomingArray != 0u) {                                 // 0x247b40..0x247b48
                const uint32_t backPointer =
                    object_wire::read(incomingArray, 0x08u);             // 0x247b4c
                const uint32_t refs =
                    object_wire::read(incomingArray, 0x00u);             // 0x247b50
                if (backPointer == 0u) {
                    object_wire::write(incomingArray, 0x08u, slotAddress); // 0x247b58
                }
                object_wire::write(incomingArray, 0x00u, refs + 1u);    // 0x247b5c..0x247b60
            }
            break;
        }
        case 3u:
        case 7u:
        case 14u:
            object_wire::write(slotAddress, 0x00u,
                               object_wire::read(assignedAddress, 0x00u)); // 0x247a34
            break;
        case 6u: {
            object_wire::write(slotAddress, 0x00u,
                               object_wire::read(assignedAddress, 0x00u)); // 0x247b18
            if (object_wire::read(assignedAddress, 0x00u) != 0u) {    // 0x247b20 live check
                YYObjectBase *const contextTop = GetContextStackTop(); // 0x247b2c
                const uint32_t liveObject =
                    object_wire::read(assignedAddress, 0x00u);          // 0x247b30 second live read
                DeterminePotentialRoot(
                    contextTop,
                    reinterpret_cast<YYObjectBase *>(
                        static_cast<uintptr_t>(liveObject)));           // 0x247b34
            }
            break;
        }
        case 4u:
        case 5u:
        case 8u:
        case 9u:
        case 11u:
        case 12u:
        default:
            break;                                                     // 0x247a3c
        }

        /* Re-read +0x04 after the dispatch. If it is zero, use the real
         * InternalGetYYVar result; do not reuse the earlier slot address. */
        const uint32_t liveStorageAddress =
            object_wire::read(arrayObjectAddress, 0x04u);               // 0x247a3c
        if (liveStorageAddress == 0u) {                                // 0x247a40..0x247a44
            RValue *const liveSlot = arrayObject->InternalGetYYVar(
                static_cast<int32_t>(index));                           // 0x247bc4..0x247bd0
            object_wire::write(object_wire::address(liveSlot), 0x08u, 6u); // 0x247a4c..0x247a50
        } else {
            object_wire::write(liveStorageAddress + (index << 4u),
                               0x08u, 6u);                              // 0x247a48..0x247a50
        }
    }

    PopContextStack();                                                 // 0x247a54
    return 1u;                                                         // 0x247a58
}

/* @0x199b20..0x199b84 (25 words, no pool). This emits the exact
 * YYObjectBase::Add(const char*, void*, int) symbol and observed argument ABI.
 * The candidate uses void because the observed JSArrayPut caller does not
 * consume r0; this does not establish the original C++ source return type.
 * The opaque pointer is copied as its original 32-bit word; offsets remain
 * raw, not a class layout.
 */
extern "C" void YYObjectBaseAddOpaqueValue(YYObjectBase *self,
                                           const char *name,
                                           void *value,
                                           int attributes) {
    if (self->IsExtensible() == 0u) {                                 // 0x199b34..0x199b3c
        return;
    }
    RValue *const slot = YYObjectBaseFindOrAllocValue(self, name);    // 0x199b40..0x199b4c
    const uint32_t slotAddress = object_wire::address(slot);
    const uint32_t rawKind = object_wire::read(slotAddress, 0x0cu);    // 0x199b4c
    if (((rawKind - 1u) & 0x00fffffcu) == 0u) {                       // 0x199b54..0x199b64
        FREE_RValue__Pre(slot);                                        // 0x199b7c
    }

    const uint32_t valueWord = static_cast<uint32_t>(
        reinterpret_cast<uintptr_t>(value));
    object_wire::write(slotAddress, 0x00u, valueWord);                 // 0x199b68..0x199b6c
    object_wire::write(slotAddress, 0x08u,
                       static_cast<uint32_t>(attributes));             // 0x199b70
    object_wire::write(slotAddress, 0x0cu, 3u);                        // 0x199b74
}

