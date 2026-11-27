#include "object_helpers.hpp"

/* FreeRValue leaf recovery, 0x190e84..0x190ef0 (108B, 27 words incl. one
 * GOT-literal word) in libyoyo_armv7.so, SHA-256
 * 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a.
 * tier: bytecode_anchored. anchors: the global _rvalue is a 20B inline page
 * pool object at 0x536d88 reached through GOT slot 0x3f0678 (0x190e84/0x190e88),
 * pageHead at pool+0x04, freeHead +0x08, count0c +0x0c, count10 +0x10; every
 * pool node links at +0x00 and owns the half-open data range
 * [page+0x08, page+0x100008).
 * gap: the page producer, bad/cyclic chains (a cycle spins here forever, as in
 * the original), concurrency and unwind are unproved.
 * The second and third parameters are not consumed by the original: r1/r2 are
 * overwritten at 0x190e98/0x190e9c before use, so no out-link is invented.
 * This is pool-specific reclaim, not a generic free: no kind check, no
 * destructor, no MMFree, no clearing of words other than value+0x00.
 */
void FreeRValue(RValue *value, RValue **, RValue **) {
    // 0x190e8c..0x190e94: load pageHead (+0x04); null pageHead returns untouched.
    for (VMStackPagePrefix *page = rvalue_state::livePages().pageHead;
         page != nullptr;
         page = static_cast<volatile VMStackPagePrefix *>(page)->next) { // live +0x00 after a miss
        const uint32_t pageAddr = object_wire::address(page);
        // 0x190e98 add r1,r3,#8 / 0x190e9c+0x190ea4 add r2,r3,#0x100000 then +8:
        // two separate wrapping uint32 adds, kept as such.
        const uint32_t lo = pageAddr + 0x8u;
        const uint32_t hi = (pageAddr + 0x100000u) + 0x8u;
        const uint32_t v = object_wire::address(value);
        if (v < lo) { // 0x190ea0 cmp / 0x190ea8 blo: below the page, scan next
            continue;
        }
        if (v >= hi) { // 0x190eac cmp r2,r0 / 0x190eb0 bhi miss: above it too
            continue;
        }
        // Hit: only value inside [page+0x08, page+0x100008) is reclaimed.
        volatile rvalue_state::RValuePagePool &pool = rvalue_state::livePages();
        const uint32_t oldFree = object_wire::address(pool.freeHead); // 0x190ec4 +0x08
        const uint32_t newCount10 = pool.freeCount + 1u; // 0x190ec8 +0x10, 0x190ed0 add
        const uint32_t newCount0c = pool.activeCount - 1u; // 0x190ecc +0x0c, 0x190ed8 sub
        object_wire::write(v, 0x0u, oldFree); // 0x190ed4: first word = old freeHead
        pool.freeHead = reinterpret_cast<uint8_t *>(static_cast<uintptr_t>(v)); // 0x190edc
        pool.freeCount = newCount10; // 0x190ee0
        pool.activeCount = newCount0c; // 0x190ee4
        return;                    // 0x190ee8
    }
    // Chain exhausted: original bx lr with every pool field and the value
    // left exactly as found.
}


/* FREE_RValue__Pre declarations: original ABI providers, not local stubs. */
extern void YYFree(const void *);                 // _Z6YYFreePKv @ 0xcef90
extern void YYStrFree(const char *);               // _Z9YYStrFreePKc @ 0xdc414
extern void LOCK_RVALUE_MUTEX();                   // _Z17LOCK_RVALUE_MUTEXv @ 0x190f2c (bx lr)
extern void UNLOCK_RVALUE_MUTEX();                 // _Z19UNLOCK_RVALUE_MUTEXv @ 0x190f30 (bx lr)
extern void RefThingConstCharDec(void *)
    __asm__("_ZN9_RefThingIPKcE3decEv");           // weak provider @ 0xc09f8
extern void operator delete(void *) noexcept;

namespace {
using RawValue = uint32_t;
using ValueDestructor = void (*)(void *);

[[maybe_unused]] inline const void *rawConstPointer(uint32_t address) {
    return reinterpret_cast<const void *>(static_cast<uintptr_t>(address));
}
[[maybe_unused]] inline void *rawPointer(uint32_t address) {
    return reinterpret_cast<void *>(static_cast<uintptr_t>(address));
}
[[maybe_unused]] inline int32_t signedWord(uint32_t bits) {
    return static_cast<int32_t>(bits);
}

[[maybe_unused]] void release_ref_root(uint32_t valueAddress, uint32_t refAddress);
[[maybe_unused]] void release_ref_in_array(uint32_t valueAddress, uint32_t refAddress);
[[maybe_unused]] void release_virtual_value(uint32_t valueAddress);
[[maybe_unused]] void release_array_level(uint32_t valueAddress, unsigned level);
[[maybe_unused]] void release_array_element(uint32_t valueAddress, unsigned level);
[[maybe_unused]] void release_array_0(uint32_t valueAddress);
[[maybe_unused]] void release_array_1(uint32_t valueAddress);
[[maybe_unused]] void release_array_2(uint32_t valueAddress);
[[maybe_unused]] void release_array_3(uint32_t valueAddress);

/* Root RValue kind 1: 0xc0ab0..0xc0aec. Preserve the original repeated
 * zero-count cleanup ladder (including its extra frees/deletes and no-op
 * lock calls); do not collapse it to one conventional refcount decrement. */
[[maybe_unused]] void release_ref_root(uint32_t valueAddress, uint32_t refAddress) {
    if (refAddress != 0u) {
        LOCK_RVALUE_MUTEX();                       // 0xc0ac0
        const uint32_t first = object_wire::read(refAddress, 4u) - 1u; // 0xc0ac4..c0acc
        object_wire::write(refAddress, 4u, first); // 0xc0acc
        if (first == 0u) {                         // 0xc0ad0..c0ad4
            const uint32_t text = object_wire::read(refAddress, 0u); // 0xc0b78
            YYFree(rawConstPointer(text));          // 0xc0b7c
            object_wire::write(refAddress, 0u, first); // 0xc0b80
            object_wire::write(refAddress, 8u, first); // 0xc0b84
            LOCK_RVALUE_MUTEX();                    // 0xc0b88
            const uint32_t second = object_wire::read(refAddress, 4u) - 1u; // 0xc0b8c..c0b94
            object_wire::write(refAddress, 4u, second); // 0xc0b94
            if (second == 0u) {                     // 0xc0b98..0xc12bc
                const uint32_t text2 = object_wire::read(refAddress, 0u); // 0xc12bc
                YYFree(rawConstPointer(text2));     // 0xc12c0
                object_wire::write(refAddress, 0u, second); // 0xc12c4
                object_wire::write(refAddress, 8u, second); // 0xc12c8
                LOCK_RVALUE_MUTEX();                // 0xc12cc
                const uint32_t third = object_wire::read(refAddress, 4u) - 1u; // 0xc12d0..c12d8
                object_wire::write(refAddress, 4u, third); // 0xc12d8
                if (third == 0u) {                  // 0xc12dc..0xc12f4
                    const uint32_t text3 = object_wire::read(refAddress, 0u); // 0xc12f4
                    YYFree(rawConstPointer(text3)); // 0xc12f8
                    object_wire::write(refAddress, 0u, third); // 0xc12fc
                    object_wire::write(refAddress, 8u, third); // 0xc1300
                    LOCK_RVALUE_MUTEX();            // 0xc1304
                    const uint32_t fourth = object_wire::read(refAddress, 4u) - 1u; // 0xc1308..c1310
                    object_wire::write(refAddress, 4u, fourth); // 0xc1310
                    if (fourth == 0u) {             // 0xc1314..0xc1338
                        const uint32_t text4 = object_wire::read(refAddress, 0u); // 0xc131c
                        YYFree(rawConstPointer(text4)); // 0xc1320
                        object_wire::write(refAddress, 0u, fourth); // 0xc1324
                        object_wire::write(refAddress, 8u, fourth); // 0xc1328
                        RefThingConstCharDec(rawPointer(refAddress)); // 0xc1330
                        ::operator delete(rawPointer(refAddress)); // 0xc1338
                    }
                    UNLOCK_RVALUE_MUTEX();          // 0xc133c
                    ::operator delete(rawPointer(refAddress)); // 0xc1344
                }
                UNLOCK_RVALUE_MUTEX();              // 0xc12e4
                ::operator delete(rawPointer(refAddress)); // 0xc12ec
            }
            UNLOCK_RVALUE_MUTEX();                  // 0xc0ba0
            ::operator delete(rawPointer(refAddress)); // 0xc0ba8
        }
        UNLOCK_RVALUE_MUTEX();                      // 0xc0ad8 (also reached after inner tails)
    }
    object_wire::write(valueAddress, 0u, 0u);        // 0xc0adc..0xc0ae4; both null/non-null paths
}

/* Array-element kind 1: the three inlined levels at 0xc0c80, 0xc0e98 and
 * 0xc1094 each do two explicit decrements; a zero second count calls the
 * already-recovered weak _RefThing::dec provider before the tail deletes. */
[[maybe_unused]] void release_ref_in_array(uint32_t valueAddress, uint32_t refAddress) {
    if (refAddress != 0u) {
        LOCK_RVALUE_MUTEX();                       // 0xc0c90 / 0xc0ea4 / 0xc10a0
        const uint32_t first = object_wire::read(refAddress, 4u) - 1u;
        object_wire::write(refAddress, 4u, first);
        if (first == 0u) {
            const uint32_t text = object_wire::read(refAddress, 0u);
            YYFree(rawConstPointer(text));
            object_wire::write(refAddress, 0u, first);
            object_wire::write(refAddress, 8u, first);
            LOCK_RVALUE_MUTEX();                  // 0xc0da4 / 0xc0fa0 / 0xc1198
            const uint32_t second = object_wire::read(refAddress, 4u) - 1u;
            object_wire::write(refAddress, 4u, second);
            if (second == 0u) {
                const uint32_t text2 = object_wire::read(refAddress, 0u);
                YYFree(rawConstPointer(text2));
                object_wire::write(refAddress, 0u, second);
                object_wire::write(refAddress, 8u, second);
                RefThingConstCharDec(rawPointer(refAddress)); // 0xc0dd0 / 0xc0fcc / 0xc129c
                ::operator delete(rawPointer(refAddress));
            }
            UNLOCK_RVALUE_MUTEX();                 // 0xc0ddc / 0xc0fd8 / 0xc11b0
            ::operator delete(rawPointer(refAddress));
        }
        UNLOCK_RVALUE_MUTEX();                     // 0xc0ca8 / 0xc0ebc / 0xc10b8
    }
    object_wire::write(valueAddress, 0u, 0u);       // 0xc0cac / 0xc0ec0 / 0xc10bc
}

/* Kind 3 uses the original bit-3 gate, then the object's address point slot
 * +4; there is no reference count, holder clear, or RValue clear here. */
[[maybe_unused]] void release_virtual_value(uint32_t valueAddress) {
    if ((object_wire::read(valueAddress, 8u) & 8u) == 0u) return; // 0xc0af4..c0afc
    const uint32_t object = object_wire::read(valueAddress, 0u); // 0xc0b00
    if (object == 0u) return;                       // 0xc0b04..0xc0b08
    const uint32_t vtable = object_wire::read(object, 0u); // 0xc0b0c
    const uint32_t target = object_wire::read(vtable, 4u); // 0xc0b10
    reinterpret_cast<ValueDestructor>(static_cast<uintptr_t>(target))(rawPointer(object)); // 0xc0b14
}

/* The four array levels correspond to the three inlined child layers and the
 * original recursive edge at 0xc122c. All address/count arithmetic is uint32
 * or signed-word arithmetic to retain ARM32 wrap and signed branch tests. */
[[maybe_unused]] void release_array_level(uint32_t valueAddress, unsigned level) {
    const uint32_t arrayAddress = object_wire::read(valueAddress, 0u); // 0xc0b24 / c0d4c / c0e98 / c1150
    if (arrayAddress == 0u) return;                    // null array returns without clearing the holder

    LOCK_RVALUE_MUTEX();                               // 0xc0b34 / c0d5c / c0f5c / c115c
    if (object_wire::read(arrayAddress, 8u) == valueAddress) { // 0xc0b40..c0b60, holder compare
        object_wire::write(arrayAddress, 8u, 0u);      // conditional back-reference clear
    }
    const uint32_t decremented = object_wire::read(arrayAddress, 0u) - 1u; // 0xc0b44 / child variants
    object_wire::write(arrayAddress, 0u, decremented); // stored before signed branch
    if (signedWord(decremented) > 0) {                 // 0xc0b64..0xc0b74; no holder clear
        UNLOCK_RVALUE_MUTEX();
        return;
    }

    int32_t chunkIndex = 0;
    int32_t chunkCount = signedWord(object_wire::read(arrayAddress, 0x10u)); // live signed count
    while (chunkIndex < chunkCount) {                  // original BGT/BLT loop condition
        const uint32_t chunks = object_wire::read(arrayAddress, 4u); // live +4 per chunk
        const uint32_t descriptor = chunks + static_cast<uint32_t>(chunkIndex) * 8u;
        const uint32_t elementCount = object_wire::read(descriptor, 0u); // descriptor +0
        const uint32_t elements = object_wire::read(descriptor, 4u); // descriptor +4
        const uint32_t end = elements + elementCount * 16u; // ARM32 wrapping count*16 and add
        uint32_t cursor = elements;
        while (cursor < end) {                         // unsigned BHS/BLO range checks
            release_array_element(cursor, level);
            cursor += 16u;                             // RValue stride, ARM32 wrapping
        }

        const uint32_t liveElements = object_wire::read(descriptor, 4u); // reload after callbacks
        YYStrFree(reinterpret_cast<const char *>(rawPointer(liveElements))); // 0xc0ccc etc
        object_wire::write(descriptor, 4u, 0u);        // clear after YYStrFree
        ++chunkIndex;
        chunkCount = signedWord(object_wire::read(arrayAddress, 0x10u)); // live loop-bound reload
    }

    const uint32_t liveChunks = object_wire::read(arrayAddress, 4u); // 0xc0cf4 / nested equivalents
    YYStrFree(reinterpret_cast<const char *>(rawPointer(liveChunks))); // container array #2
    object_wire::write(arrayAddress, 4u, 0u);         // clear +4 after free
    YYStrFree(reinterpret_cast<const char *>(rawPointer(arrayAddress))); // container array #3
    object_wire::write(valueAddress, 0u, 0u);          // root/callee low-word clear after destruction
    UNLOCK_RVALUE_MUTEX();                             // common array epilogue
}

[[maybe_unused]] void release_array_element(uint32_t valueAddress, unsigned level) {
    const uint32_t rawKind = object_wire::read(valueAddress, 0x0cu);
    const uint32_t dispatch = ((rawKind - 1u) & 0x00ffffffu) & ~3u; // 0xc0c50..c0c5c
    if (dispatch == 0u) {                             // only masked kinds 1..4 enter the local switch
        const uint32_t kind = rawKind & 0x00ffffffu;
        if (level >= 3u) {                            // 0xc1210..c122c; weak self edge for 1..4
            FREE_RValue__Pre(reinterpret_cast<RValue *>(static_cast<uintptr_t>(valueAddress)));
        } else if (kind == 1u) {                      // 0xc0c78 / c0e90 / c108c
            release_ref_in_array(valueAddress, object_wire::read(valueAddress, 0u));
        } else if (kind == 2u) {                      // 0xc0c68 / c0e80 / c107c
            if (level == 0u) release_array_1(valueAddress);
            else if (level == 1u) release_array_2(valueAddress);
            else release_array_3(valueAddress);
        } else if (kind == 3u) {                      // 0xc0c70 / c0e88 / c1084
            release_virtual_value(valueAddress);
        }
        // kind 4 reaches the switch but has no release operation in the original.
    }
    object_wire::write(valueAddress, 8u, 0u);         // epilogue: auxiliary word first
    object_wire::write(valueAddress, 0x0cu, 5u);      // then sentinel kind
    object_wire::write(valueAddress, 0u, 0u);         // finally payload word
}

[[maybe_unused]] void release_array_0(uint32_t valueAddress) { release_array_level(valueAddress, 0u); }
[[maybe_unused]] void release_array_1(uint32_t valueAddress) { release_array_level(valueAddress, 1u); }
[[maybe_unused]] void release_array_2(uint32_t valueAddress) { release_array_level(valueAddress, 2u); }
[[maybe_unused]] void release_array_3(uint32_t valueAddress) { release_array_level(valueAddress, 3u); }
} // namespace

/* @0xc0a7c..0xc134c (2256 bytes / 564 ARM words), original weak provider.
 * The outer discriminator is exactly BIC tag,#0xff000000, then CMP 2/3/1.
 * It is not tag!=0: 0x40000001 and 0x80000001 enter kind 1; 0x00000105
 * returns untouched. Array item dispatch repeats the original (tag-1),
 * top-byte clear, low-two-bit gate before its 1/2/3 subdispatch.
 *
 * Address map: c0a7c..c0aac discriminator/default return; c0ab0..c0aec
 * root kind-1 release; c0af0..c0b1c conditional vtable+4 delete; c0b20..c0b78
 * root kind-2 count/back-reference path; c0b78..c0bb0 ref cleanup ladder;
 * c0bb0..c0d14 first array/chunk walk; c0d18..c0d44 nested kind-3;
 * c0d48..c0d90 first nested array; c0d94..c0de8 nested kind-1;
 * c0dec..c0f20 second chunk walk; c0f24..c0f48 nested kind-3;
 * c0f4c..c0f88 second nested array; c0f90..c0fe4 nested kind-1;
 * c0fe8..c1124 third chunk walk; c1128..c114c nested kind-3;
 * c1150..c1184 third nested array; c1188..c11bc nested kind-1;
 * c11c0..c1274 fourth chunk walk with the original self-call at c122c;
 * c1278..c1348 are shared exits and the zero-count RefThing tail ladder.
 *
 * Fields remain raw offsets; no complete RValue/array/RefThing layout is
 * claimed. `YYStrFree` is used for all three array frees; no array delete is
 * introduced. Static candidate only: no execution, EHABI, fault, race, or
 * final-link equivalence claim. */
void FREE_RValue__Pre(RValue *value) __attribute__((weak, noinline));
void FREE_RValue__Pre(RValue *value) {
    const uint32_t valueAddress = object_wire::address(value); // 0xc0a7c
    const uint32_t rawKind = object_wire::read(valueAddress, 0x0cu); // 0xc0a7c
    const uint32_t kind = rawKind & 0x00ffffffu;       // 0xc0a84 bic top byte

    if (kind == 2u) {                                 // 0xc0a8c..0xc0a94
        release_array_0(valueAddress);                // 0xc0b20 entry; shared array epilogues
        return;
    }
    if (kind == 3u) {                                 // 0xc0a98..0xc0a9c
        release_virtual_value(valueAddress);          // no RValue writeback on either path
        return;
    }
    if (kind == 1u) {                                 // 0xc0aa0..0xc0aa4
        const uint32_t refAddress = object_wire::read(valueAddress, 0u); // 0xc0ab4
        release_ref_root(valueAddress, refAddress);   // zero low word on null and non-null paths
        return;
    }
    // c0aa8..c0aac: no payload read or RValue write for every other masked tag.
}
