#include "object_helpers.hpp"
#include "../scripting/context_stack.hpp"
#include "../vm_exec/vm_entry_runtime.hpp"

/* Static ARM32 recovery on the pinned libyoyo image
 * 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a.
 * The four bodies recover JS_Object_Put's type-error/array-index branches,
 * the property-definition callback wrapper, and its argument-slot helper.
 * RValue and object fields remain wire images; no complete class layout or
 * source-level ownership API is inferred here.
 */
class CInstance;

extern void YYCreateString(RValue *, const char *); // _Z14YYCreateStringP6RValuePKc @ 0xe5258
extern void F_JSTypeErrorCall(RValue &, CInstance *, CInstance *, int, RValue *);
// _Z17F_JSTypeErrorCallR6RValueP9CInstanceS2_iPS_ @ 0x244134; return unused
extern void F_JSThrow(RValue &, CInstance *, CInstance *, int, RValue *);
// _Z9F_JSThrowR6RValueP9CInstanceS2_iPS_ @ 0x24e33c; return unused
void JSArrayPut(RValue *, RValue *, RValue *); // _Z10JSArrayPutP6RValueS0_S0_ @ 0x247c68
void JS_DefineOwnProperty(YYObjectBase *, const char *, RValue *, bool)
    __attribute__((noinline));
// _Z20JS_DefineOwnPropertyP12YYObjectBasePKcP6RValueb @ 0x248394
extern "C" long atol(const char *); // PLT @ 0xb66c4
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
