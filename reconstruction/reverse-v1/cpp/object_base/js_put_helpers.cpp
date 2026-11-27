#include "object_helpers.hpp"

/* Static ARM32 recovery on the pinned libyoyo image
 * 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a.
 * The two bodies are JS_Object_Put's observed type-error and array-index
 * branches. RValue and object fields remain wire images; no class layout or
 * source-level ownership API is inferred here.
 */
class CInstance;

extern void YYCreateString(RValue *, const char *); // _Z14YYCreateStringP6RValuePKc @ 0xe5258
extern void F_JSTypeErrorCall(RValue &, CInstance *, CInstance *, int, RValue *);
// _Z17F_JSTypeErrorCallR6RValueP9CInstanceS2_iPS_ @ 0x244134; return unused
extern void F_JSThrow(RValue &, CInstance *, CInstance *, int, RValue *);
// _Z9F_JSThrowR6RValueP9CInstanceS2_iPS_ @ 0x24e33c; return unused
void JSArrayPut(RValue *, RValue *, RValue *); // _Z10JSArrayPutP6RValueS0_S0_ @ 0x247c68
void JS_DefineOwnProperty(YYObjectBase *, const char *, RValue *, bool);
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
