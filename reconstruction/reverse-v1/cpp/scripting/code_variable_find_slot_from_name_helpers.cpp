/* C++ name-slot helpers and char-const hash providers recovered from the pinned
 * ARMv7 ELF.
 * Image SHA256: 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a.
 * Entries: _Z39Code_Variable_Find_Slot_From_Local_NamePKc @0xd1f74 (224B,
 * body SHA256 5975070a4e732a83169d488259363c39d2327a344551393180c6c80bdc70417d),
 * _Z40Code_Variable_Find_Slot_From_Global_NamePKc @0xd2054 (108B,
 * body SHA256 b78799f4458a3ed0e54c566f6a7e4a5450c29b9b31a3b2824b6bf3a77d3f426e),
 * _Z21CHashMapCalculateHashIPKcEjT_ @0x1eeb88 (32B, body SHA256
 * f7a80f18eabb1c8383e7a5c58869c5a61785e37c49e60393e3f432ca0b4d24a2),
 * _Z19CHashMapCompareKeysIPKcEbT_S2_ @0x1eeba8 (20B, body SHA256
 * c19c3f629be580aa8eed8a6608a6774cec35d5cf68a42f268a22bceadfe33b8e), and
 * _Z10murmurhashPKcjj @0x1eea84 (260B, body SHA256
 * fae52f464eb454eaf729d377e5bd73765f1559eb10822fd5c0241d28fbee282a).
 * tier: bytecode_anchored; these are static C++ candidates, not execution or
 * runtime-equivalence evidence. Unknown data fields remain raw +0xNN accesses.
 * Open dependencies: the map-object contents reached through g_instanceVarLookup
 * and the g_VarNamesGlobal table producer/state. These CHashMap providers and
 * the internal murmurhash body are defined in this TU.
 */
#include "script_runtime.hpp"

#include <string.h>

/* The hash helper has external C++ linkage with the original mangled name.
 * Its three register arguments are (value, byte_length, seed), and its return
 * is the raw 32-bit hash word.  All arithmetic below is uint32_t wraparound.
 */
__attribute__((noinline)) uint32_t murmurhash(const char *value, uint32_t length, uint32_t seed) {
    const unsigned char *const bytes =
        reinterpret_cast<const unsigned char *>(value);

    /* @0x1eea84 push {r4, r5, r6, r7, r8, r9}: callee-save frame, supplied by
     * the C++ ABI. @0x1eea88 lsr r8, r1, #2 gives the complete-word count.
     * @0x1eea8c rsb r7, r8, #0; @0x1eea90 cmp r7, #0; @0x1eea94 add
     * r9, r0, r8, lsl #2; @0x1eea98 beq skip complete-word processing.
     */
    const uint32_t blockCount = length >> 2;
    /* @0x1eea9c rsb r6, r7, r7, lsl #30; @0x1eeaa8 add r7, r9, r7,
     * lsl #2; @0x1eeaac lsl r6, r6, #2. With uint32_t wrap these compute
     * blockCount*4 bytes and reset the working pointer to bytes.
     */
    const uint32_t blockBytes = blockCount << 2;
    const unsigned char *tail = bytes;
    if (blockBytes != 0u) {
        tail = bytes + blockBytes;
    }

    uint32_t hash = seed;
    if (blockCount != 0u) {
        /* @0x1eeaa0 movw r5, #0x2d51; @0x1eeab0 movt r5, #0xcc9e
         * produce 0xcc9e2d51. @0x1eeaa4 movw r4, #0x3593;
         * @0x1eeab4 movt r4, #0x1b87 produce 0x1b873593.
         */
        constexpr uint32_t kBlockMultiplier1 = 0xcc9e2d51u;
        constexpr uint32_t kBlockMultiplier2 = 0x1b873593u;
        constexpr uint32_t kBlockAddend = 0xe6546b64u;
        /* @0x1eeab8 mov r3, #0 initializes the byte offset. */
        uint32_t offset = 0u;
        do {
            /* @0x1eeabc ldr r12, [r7, r3]. The original performs one
             * little-endian 32-bit load; byte assembly avoids C++ alignment
             * and aliasing assumptions while preserving its word value.
             */
            const uint32_t word =
                static_cast<uint32_t>(bytes[offset]) |
                (static_cast<uint32_t>(bytes[offset + 1u]) << 8) |
                (static_cast<uint32_t>(bytes[offset + 2u]) << 16) |
                (static_cast<uint32_t>(bytes[offset + 3u]) << 24);
            /* @0x1eeac0 add r3, r3, #4; @0x1eeac4 cmp r3, r6. The
             * compare's loop decision is consumed at the original BNE below.
             */
            offset += 4u;

            /* @0x1eeac8 mul r12, r5, r12; @0x1eeacc ror r12, r12, #17;
             * @0x1eead0 mul r12, r4, r12: key-word mix, with the two
             * multipliers formed from the immediate halves above.
             */
            uint32_t mixed = word * kBlockMultiplier1;
            mixed = (mixed >> 17) | (mixed << 15);
            mixed *= kBlockMultiplier2;
            /* @0x1eead4 eor r12, r2, r12 folds the mixed word into hash.
             * @0x1eead8 movw r2, #0x6b64; @0x1eeadc movt r2, #0xe654
             * form 0xe6546b64. @0x1eeae0 ror r12, r12, #19;
             * @0x1eeae4 add r12, r12, r12, lsl #2; @0x1eeae8 add r2,
             * r12, r2 implement ROR19 then *5 + 0xe6546b64.
             */
            hash ^= mixed;
            hash = (hash >> 19) | (hash << 13);
            hash = hash * 5u + kBlockAddend;
            /* @0x1eeaec bne returns to 0x1eeabc while offset != blockBytes. */
        } while (offset != blockBytes);
    }

    /* @0x1eeaf0 and r3, r1, #3; @0x1eeaf4 cmp r3, #2 and @0x1eeaf8
     * beq select the two-byte path; @0x1eeafc cmp r3, #3 and @0x1eeb00
     * beq select three bytes; @0x1eeb04 cmp r3, #1 and @0x1eeb08 beq
     * select one byte. The zero-byte path skips tail mixing.
     */
    const uint32_t remainder = length & 3u;
    uint32_t tailWord = 0u;
    if (remainder == 3u) {
        /* @0x1eeb6c ldrb r4, [r9, #0x2]; @0x1eeb70 lsl r4, r4, #16;
         * @0x1eeb74 ldrb r3, [r9, #0x1]; @0x1eeb78 orr r4, r4, r3,
         * lsl #8. This is the high 16 bits of the little-endian tail word.
         */
        tailWord = static_cast<uint32_t>(tail[2]) << 16;
        tailWord |= static_cast<uint32_t>(tail[1]) << 8;
    } else if (remainder == 2u) {
        /* @0x1eeb80 mov r4, #0; @0x1eeb84 b 0x1eeb74; the shared second
         * byte load/OR above starts at byte 1 and leaves byte 0 clear.
         */
        tailWord = 0u;
        tailWord |= static_cast<uint32_t>(tail[1]) << 8;
    } else if (remainder == 1u) {
        /* @0x1eeb3c mov r4, #0 establishes the one-byte path's high bits. */
        tailWord = 0u;
    }

    if (remainder != 0u) {
        /* @0x1eeb40 ldrb r12, [r0, r8, lsl #2] loads tail byte 0;
         * @0x1eeb44 movw r0, #0x2d51; @0x1eeb48 movt r0, #0xcc9e
         * form 0xcc9e2d51; @0x1eeb4c movw r3, #0x3593;
         * @0x1eeb54 movt r3, #0x1b87 form 0x1b873593.
         */
        uint32_t mixedTail = tailWord ^ static_cast<uint32_t>(tail[0]);
        /* @0x1eeb50 eor r12, r4, r12; @0x1eeb58 mul r0, r0, r12;
         * @0x1eeb5c ror r0, r0, #17; @0x1eeb60 mul r3, r3, r0;
         * @0x1eeb64 eor r2, r2, r3; @0x1eeb68 b to 0x1eeb0c.
         * @0x1eeb7c b to 0x1eeb40 joins the two-/three-byte paths here.
         */
        mixedTail *= 0xcc9e2d51u;
        mixedTail = (mixedTail >> 17) | (mixedTail << 15);
        mixedTail *= 0x1b873593u;
        hash ^= mixedTail;
    }

    /* @0x1eeb0c eor r2, r2, r1 incorporates the full byte length even when
     * there is no tail. @0x1eeb10 movw r12, #0xca6b; @0x1eeb14 movt r12,
     * #0x85eb form 0x85ebca6b. @0x1eeb18 movw r3, #0xae35;
     * @0x1eeb20 movt r3, #0xc2b2 form 0xc2b2ae35.
     * @0x1eeb24 pop {r4, r5, r6, r7, r8, r9} restores callee-saved
     * temporaries before the original final mixing sequence.
     */
    hash ^= length;
    hash ^= hash >> 16;                 // @0x1eeb1c
    hash *= 0x85ebca6bu;                // @0x1eeb28 mul r0, r12, r2
    hash ^= hash >> 13;                 // @0x1eeb2c
    hash *= 0xc2b2ae35u;                // @0x1eeb30 mul r0, r3, r0
    hash ^= hash >> 16;                 // @0x1eeb34
    return hash;                        // @0x1eeb38 bx lr
}

template <typename Key>
uint32_t CHashMapCalculateHash(Key value);

template <typename Key>
bool CHashMapCompareKeys(Key left, Key right);

template <>
__attribute__((noinline)) uint32_t CHashMapCalculateHash<const char *>(const char *value) {
    /* @0x1eeb90 calls strlen@plt; @0x1eeba4 tail-branches to murmurhash.
     * The third argument is the literal zero loaded at @0x1eeb94.
     */
    const uint32_t length = static_cast<uint32_t>(strlen(value));
    return murmurhash(value, length, 0u);
}

template <>
__attribute__((noinline)) bool CHashMapCompareKeys<const char *>(const char *left, const char *right) {
    /* @0x1eebac calls strcmp@plt; RSBS + MOVLO at @0x1eebb0..b4 maps
     * exactly strcmp(...) == 0 to the returned bool.
     */
    return strcmp(left, right) == 0;
}

/* The relocation targets are data symbols in the pinned image. They are raw
 * storage declarations here; no complete source-level structures are claimed.
 */
extern "C" unsigned char g_instanceVarLookup[]; // 0x47a178, 4B object
extern "C" unsigned char g_VarNamesGlobal[];    // 0x47a19c, 16B object

namespace {
constexpr uint32_t kSignBit = 0x80000000u;
constexpr uint32_t kNoSlot = 0xffffffffu;

/* ARM CMP/B<cond> signed ordering, expressed on the original 32-bit words. */
inline bool arm_signed_less(uint32_t left, uint32_t right) {
    return (left ^ kSignBit) < (right ^ kSignBit);
}

inline uint32_t entry_byte_offset(uint32_t index) {
    /* The observed table stride is 3 words (0x0c), with 32-bit wrap. */
    return ((index << 1) + index) << 2;
}
} // namespace

int Code_Variable_Find_Slot_From_Local_Name(const char *name) {
    /* @0xd1f74 ldr r3,[pc,#0xd4]; @0xd1f7c ldr r3,[pc,r3]:
     * pool 0xd2050 -> R_ARM_RELATIVE slot 0x3edbac -> g_instanceVarLookup
     * (0x47a178). @0xd1f84 loads that cell's word; no null guard follows.
     */
    const uint32_t lookupCell = object_wire::address(g_instanceVarLookup);
    const uint32_t mapAddress = object_wire::read(lookupCell, 0x00u);

    /* @0xd1f88 is the real const-char-pointer hash specialization. */
    const uint32_t hash = CHashMapCalculateHash<const char *>(name);

    /* @0xd1f8c/+0x08 and @0xd1f90/+0x10 are the observed raw map words. */
    uint32_t mask = object_wire::read(mapAddress, 0x08u);
    const uint32_t initialTable = object_wire::read(mapAddress, 0x10u);
    const uint32_t normalizedHash = hash & 0x7fffffffu; // BIC at 0xd1f94
    uint32_t slot = normalizedHash & mask;              // AND at 0xd1f98
    uint32_t recordAddress = initialTable + entry_byte_offset(slot);
    uint32_t recordHash = object_wire::read(recordAddress, 0x08u);
    if (recordHash == 0u) {
        return -1; // 0xd1fac..0xd1fb0 -> 0xd2024
    }

    uint32_t attempts = 0u; // 0xd1fb4
    for (;;) {
        if (normalizedHash == recordHash) { // CMP at 0xd2000
            const uint32_t keyAddress = object_wire::read(recordAddress, 0x00u);
            const char *const storedName = reinterpret_cast<const char *>(
                static_cast<uintptr_t>(keyAddress));
            /* @0xd2010 calls the real CHashMapCompareKeys<const char*> body.
             * The original treats a nonzero result as a key match.
             */
            if (CHashMapCompareKeys<const char *>(storedName, name)) {
                /* CMN r4,#1 and CMN r4,#4 are preserved as the two raw-word
                 * wrap guards at 0xd202c/0xd2040.
                 */
                if (slot == kNoSlot) {
                    return -1;
                }
                const uint32_t liveTable = object_wire::read(mapAddress, 0x10u);
                const uint32_t resultRecord = liveTable + entry_byte_offset(slot);
                if (resultRecord == 0xfffffffcu) {
                    return -1;
                }
                /* The matched record's +0x04 word is returned unchanged. */
                return static_cast<int32_t>(object_wire::read(resultRecord, 0x04u));
            }

            /* Only the key-compare miss path reloads the +0x08 word (0xd201c). */
            mask = object_wire::read(mapAddress, 0x08u);
        }

        /* @0xd1fbc..0xd1fd4: use the raw +0x00 map word, then compute the
         * wrapped distance from the current bucket's masked hash.
         */
        const uint32_t bucketBase = object_wire::read(mapAddress, 0x00u);
        const uint32_t maskedRecordHash = recordHash & mask;
        const uint32_t nextSlot = (slot + 1u) & mask;
        const uint32_t distance =
            (bucketBase + slot - maskedRecordHash) & mask;
        const uint32_t previousAttempts = attempts;
        slot = nextSlot;      // r4 updated at 0xd1fcc
        attempts += 1u;        // r6 updated at 0xd1fe4
        if (arm_signed_less(distance, previousAttempts)) { // BLT at 0xd1fe8
            return -1;
        }

        /* @0xd1fec reloads +0x10 for each next probe; +0x08 is read at +8. */
        const uint32_t liveTable = object_wire::read(mapAddress, 0x10u);
        recordAddress = liveTable + entry_byte_offset(slot);
        recordHash = object_wire::read(recordAddress, 0x08u);
        if (recordHash == 0u) { // 0xd1ff8..0xd1ffc
            return -1;
        }
    }
}

int Code_Variable_Find_Slot_From_Global_Name(const char *name) {
    /* @0xd2054 ldr r3,[pc,#0x60]; @0xd205c ldr r3,[pc,r3]:
     * pool 0xd20bc -> R_ARM_RELATIVE slot 0x3edba4 -> g_VarNamesGlobal
     * (0x47a19c, 16B object).
     */
    const uint32_t tableAddress = object_wire::address(g_VarNamesGlobal);
    const uint32_t count = object_wire::read(tableAddress, 0x04u); // +0x04
    if (!arm_signed_less(0u, count)) { // CMP/BLE at 0xd2068..0xd206c
        return -1;
    }

    const uint32_t bound = object_wire::read(tableAddress, 0x00u); // +0x00
    const uint32_t namesAddress = object_wire::read(tableAddress, 0x0cu); // +0x0c
    uint32_t index = 0u; // 0xd2074
    for (;;) {
        /* The signed index-vs-+0x00 test gates only the names-array read. */
        if (arm_signed_less(index, bound)) { // CMP/BGE at 0xd207c..0xd2084
            const uint32_t nameAddress =
                object_wire::read(namesAddress, index << 2); // LDR at 0xd2088
            if (nameAddress != 0u) { // CMP/BEQ at 0xd208c..0xd2090
                const char *const candidate = reinterpret_cast<const char *>(
                    static_cast<uintptr_t>(nameAddress));
                if (strcmp(name, candidate) == 0) { // direct BL to strcmp@plt
                    return static_cast<int>(index); // 0xd2098..0xd20b8
                }
            }
        }

        ++index; // ADD at 0xd20a0
        if (index == count) { // CMP/BNE at 0xd20a4..0xd20a8
            return -1;
        }
    }
}
