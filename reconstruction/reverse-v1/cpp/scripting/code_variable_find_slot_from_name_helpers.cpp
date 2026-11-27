/* C++ name-slot helpers and char-const hash providers recovered from the pinned
 * ARMv7 ELF.
 * Image SHA256: 3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a.
 * Entries: _Z18Code_Variable_Initiii @0xd1d80 (500B, body SHA256
 * 1fb6dd706f56d84a0d48bba537f22f2071cad03b2ada0534751a9030470cb62d),
 * _Z39Code_Variable_Find_Slot_From_Local_NamePKc @0xd1f74 (224B,
 * body SHA256 5975070a4e732a83169d488259363c39d2327a344551393180c6c80bdc70417d),
 * _Z40Code_Variable_Find_Slot_From_Global_NamePKc @0xd2054 (108B,
 * body SHA256 b78799f4458a3ed0e54c566f6a7e4a5450c29b9b31a3b2824b6bf3a77d3f426e),
 * _Z21CHashMapCalculateHashIPKcEjT_ @0x1eeb88 (32B, body SHA256
 * f7a80f18eabb1c8383e7a5c58869c5a61785e37c49e60393e3f432ca0b4d24a2),
 * _Z19CHashMapCompareKeysIPKcEbT_S2_ @0x1eeba8 (20B, body SHA256
 * c19c3f629be580aa8eed8a6608a6774cec35d5cf68a42f268a22bceadfe33b8e),
 * _Z10murmurhashPKcjj @0x1eea84 (260B, body SHA256
 * fae52f464eb454eaf729d377e5bd73765f1559eb10822fd5c0241d28fbee282a),
 * _Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc @0xd2c84
 * (668B, body SHA256 8a54b572702661f91a35d1519af5fd91fa32bd55a27c420bbbab9201408451e4),
 * and _Z22Code_Variable_Find_SetPKcii @0xd2f20 (796B, body SHA256
 * f0646a8ed959e822a420d41fd70db4f1e3aceee9eb47f81c06f89c3ea94f5ec1).
 * tier: bytecode_anchored; these are static C++ candidates, not execution or
 * runtime-equivalence evidence. Unknown data fields remain raw +0xNN accesses.
 * Open dependencies: map contents after Init, name-table contents/lifecycle,
 * YYStrDup, CHashMap<const char*,int,7>::Insert, cARRAY_OF_POINTERS::setLength,
 * and Variable_BuiltIn_Find remain named externs. MemoryManager providers are
 * registered separately but not combined-linked. The same-TU hash/compare/
 * murmurhash providers and name-slot helpers are defined in this TU.
 */
#include "script_runtime.hpp"
#include "../object_base/gc_object_lifecycle.hpp"
#include "../vm_exec/vm_entry_runtime.hpp"
#include "../vm_buffer/vm_buffer.hpp"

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
extern "C" unsigned char g_VarNamesInstance[];  // 0x47a18c, 16B object
extern char *YYStrDup(const char *);
extern int Variable_BuiltIn_Find(const char *);

template <typename Key, typename Value, int N> class CHashMap;
template <> class CHashMap<const char *, int, 7> {
public:
    void Insert(const char *, int);
};

class cARRAY_OF_POINTERS {
public:
    void setLength(int);
};

namespace {
constexpr char kCodeVariableFindAllocSource[] =
    "jni/../jni/yoyo/../../../Files/Code/../Platform/cARRAY_CLASS.h";
constexpr char kCodeVariableFindSetSource[] =
    "jni/../jni/yoyo/../../../Platform/MemoryManager.h";
}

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

/* Original instruction-to-source map; exact opcode text is in original-words.tsv.
 * @0x0d2c84 push {r4, r5, r6, r7, r8, lr} -> entry and global-object dispatch
 * @0x0d2c88 mov r6, r1 -> entry and global-object dispatch
 * @0x0d2c8c ldr r5, [pc, #0x270]        @ 0xd2f04 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x280> -> entry and global-object dispatch
 * @0x0d2c90 sub sp, sp, #8 -> entry and global-object dispatch
 * @0x0d2c94 ldr r3, [pc, #0x26c]        @ 0xd2f08 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x284> -> entry and global-object dispatch
 * @0x0d2c98 add r5, pc, r5 -> entry and global-object dispatch
 * @0x0d2c9c ldr r3, [r5, r3] -> entry and global-object dispatch
 * @0x0d2ca0 ldr r3, [r3] -> entry and global-object dispatch
 * @0x0d2ca4 cmp r3, r0 -> entry and global-object dispatch
 * @0x0d2ca8 mov r0, r1 -> entry and global-object dispatch
 * @0x0d2cac beq 0xd2cc8 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x44> @ imm = #0x14 -> entry and global-object dispatch
 * @0x0d2cb0 bl 0xd1f74 <_Z39Code_Variable_Find_Slot_From_Local_NamePKc> @ imm = #-0xd44 -> local-name lookup and signed miss return
 * @0x0d2cb4 subs r4, r0, #0 -> local-name lookup and signed miss return
 * @0x0d2cb8 blt 0xd2d60 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0xdc> @ imm = #0xa0 -> local-name lookup and signed miss return
 * @0x0d2cbc mov r0, r4 -> local-name lookup and signed miss return
 * @0x0d2cc0 add sp, sp, #8 -> local-name lookup and signed miss return
 * @0x0d2cc4 pop {r4, r5, r6, r7, r8, pc} -> local-name lookup and signed miss return
 * @0x0d2cc8 ldr r3, [pc, #0x23c]        @ 0xd2f0c <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x288> -> guard-byte selection and global-name lookup
 * @0x0d2ccc ldr r3, [r5, r3] -> guard-byte selection and global-name lookup
 * @0x0d2cd0 ldrb r7, [r3] -> guard-byte selection and global-name lookup
 * @0x0d2cd4 cmp r7, #0 -> guard-byte selection and global-name lookup
 * @0x0d2cd8 bne 0xd2cb0 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x2c> @ imm = #-0x30 -> guard-byte selection and global-name lookup
 * @0x0d2cdc bl 0xd2054 <_Z40Code_Variable_Find_Slot_From_Global_NamePKc> @ imm = #-0xc90 -> guard-byte selection and global-name lookup
 * @0x0d2ce0 subs r4, r0, #0 -> guard-byte selection and global-name lookup
 * @0x0d2ce4 bge 0xd2cbc <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x38> @ imm = #-0x30 -> guard-byte selection and global-name lookup
 * @0x0d2ce8 mov r0, r6 -> guard-byte selection and global-name lookup
 * @0x0d2cec bl 0xdb8c8 <_Z8YYStrDupPKc> @ imm = #0x8bd4 -> guard-byte selection and global-name lookup
 * @0x0d2cf0 ldr r3, [pc, #0x218]        @ 0xd2f10 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x28c> -> global-name array scan and hole store
 * @0x0d2cf4 ldr r5, [r5, r3] -> global-name array scan and hole store
 * @0x0d2cf8 ldr r1, [r5, #0x4] -> global-name array scan and hole store
 * @0x0d2cfc ldr r12, [r5] -> global-name array scan and hole store
 * @0x0d2d00 cmp r1, #0 -> global-name array scan and hole store
 * @0x0d2d04 mov r8, r0 -> global-name array scan and hole store
 * @0x0d2d08 ble 0xd2e68 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x1e4> @ imm = #0x158 -> global-name array scan and hole store
 * @0x0d2d0c cmp r12, #0 -> global-name array scan and hole store
 * @0x0d2d10 ldr r6, [r5, #0xc] -> global-name array scan and hole store
 * @0x0d2d14 ble 0xd2edc <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x258> @ imm = #0x1c0 -> global-name array scan and hole store
 * @0x0d2d18 ldr r3, [r6] -> global-name array scan and hole store
 * @0x0d2d1c cmp r3, #0 -> global-name array scan and hole store
 * @0x0d2d20 movne r4, r7 -> global-name array scan and hole store
 * @0x0d2d24 movne r3, r6 -> global-name array scan and hole store
 * @0x0d2d28 bne 0xd2d3c <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0xb8> @ imm = #0xc -> global-name array scan and hole store
 * @0x0d2d2c b 0xd2ed8 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x254> @ imm = #0x1a4 -> global-name array scan and hole store
 * @0x0d2d30 ldr r2, [r3, #0x4]! -> global-name array scan and hole store
 * @0x0d2d34 cmp r2, #0 -> global-name array scan and hole store
 * @0x0d2d38 beq 0xd2d58 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0xd4> @ imm = #0x18 -> global-name array scan and hole store
 * @0x0d2d3c add r4, r4, #1 -> global-name array scan and hole store
 * @0x0d2d40 cmp r4, r1 -> global-name array scan and hole store
 * @0x0d2d44 lsl r7, r4, #2 -> global-name array scan and hole store
 * @0x0d2d48 beq 0xd2e68 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x1e4> @ imm = #0x118 -> global-name array scan and hole store
 * @0x0d2d4c cmp r4, r12 -> global-name array scan and hole store
 * @0x0d2d50 bne 0xd2d30 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0xac> @ imm = #-0x28 -> global-name array scan and hole store
 * @0x0d2d54 lsl r7, r4, #2 -> global-name array scan and hole store
 * @0x0d2d58 str r8, [r6, r7] -> global-name array scan and hole store
 * @0x0d2d5c b 0xd2cbc <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x38> @ imm = #-0xa8 -> global-name array scan and hole store
 * @0x0d2d60 mov r0, r6 -> instance-name array scan and hole store
 * @0x0d2d64 bl 0xdb8c8 <_Z8YYStrDupPKc> @ imm = #0x8b5c -> instance-name array scan and hole store
 * @0x0d2d68 ldr r3, [pc, #0x1a4]        @ 0xd2f14 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x290> -> instance-name array scan and hole store
 * @0x0d2d6c ldr r7, [r5, r3] -> instance-name array scan and hole store
 * @0x0d2d70 ldr r12, [r7, #0x4] -> instance-name array scan and hole store
 * @0x0d2d74 ldr lr, [r7] -> instance-name array scan and hole store
 * @0x0d2d78 cmp r12, #0 -> instance-name array scan and hole store
 * @0x0d2d7c mov r8, r0 -> instance-name array scan and hole store
 * @0x0d2d80 ldrle r0, [r7, #0xc] -> instance-name array scan and hole store
 * @0x0d2d84 ble 0xd2dfc <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x178> @ imm = #0x70 -> instance-name array scan and hole store
 * @0x0d2d88 cmp lr, #0 -> instance-name array scan and hole store
 * @0x0d2d8c ble 0xd2e1c <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x198> @ imm = #0x88 -> instance-name array scan and hole store
 * @0x0d2d90 ldr r0, [r7, #0xc] -> instance-name array scan and hole store
 * @0x0d2d94 ldr r6, [r0] -> instance-name array scan and hole store
 * @0x0d2d98 cmp r6, #0 -> instance-name array scan and hole store
 * @0x0d2d9c movne r3, r0 -> instance-name array scan and hole store
 * @0x0d2da0 movne r4, #0 -> instance-name array scan and hole store
 * @0x0d2da4 bne 0xd2db8 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x134> @ imm = #0xc -> instance-name array scan and hole store
 * @0x0d2da8 b 0xd2efc <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x278> @ imm = #0x14c -> instance-name array scan and hole store
 * @0x0d2dac ldr r2, [r3, #0x4]! -> instance-name array scan and hole store
 * @0x0d2db0 cmp r2, #0 -> instance-name array scan and hole store
 * @0x0d2db4 beq 0xd2dd4 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x150> @ imm = #0x18 -> instance-name array scan and hole store
 * @0x0d2db8 add r4, r4, #1 -> instance-name array scan and hole store
 * @0x0d2dbc cmp r4, r12 -> instance-name array scan and hole store
 * @0x0d2dc0 lsl r6, r4, #2 -> instance-name array scan and hole store
 * @0x0d2dc4 beq 0xd2dfc <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x178> @ imm = #0x30 -> instance-name array scan and hole store
 * @0x0d2dc8 cmp r4, lr -> instance-name array scan and hole store
 * @0x0d2dcc bne 0xd2dac <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x128> @ imm = #-0x28 -> instance-name array scan and hole store
 * @0x0d2dd0 lsl r6, r4, #2 -> instance-name array scan and hole store
 * @0x0d2dd4 str r8, [r0, r6] -> instance-name array scan and hole store
 * @0x0d2dd8 ldr r3, [pc, #0x138]        @ 0xd2f18 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x294> -> instance hash-map insert and return
 * @0x0d2ddc mov r1, r8 -> instance hash-map insert and return
 * @0x0d2de0 mov r2, r4 -> instance hash-map insert and return
 * @0x0d2de4 ldr r3, [r5, r3] -> instance hash-map insert and return
 * @0x0d2de8 ldr r0, [r3] -> instance hash-map insert and return
 * @0x0d2dec bl 0xd261c <_ZN8CHashMapIPKciLi7EE6InsertES1_i> @ imm = #-0x7d8 -> instance hash-map insert and return
 * @0x0d2df0 mov r0, r4 -> instance hash-map insert and return
 * @0x0d2df4 add sp, sp, #8 -> instance hash-map insert and return
 * @0x0d2df8 pop {r4, r5, r6, r7, r8, pc} -> instance hash-map insert and return
 * @0x0d2dfc cmp r12, lr -> instance array append
 * @0x0d2e00 beq 0xd2e2c <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x1a8> @ imm = #0x24 -> instance array append
 * @0x0d2e04 add r0, r0, r12, lsl #2 -> instance array append
 * @0x0d2e08 add r3, r12, #1 -> instance array append
 * @0x0d2e0c mov r4, r12 -> instance array append
 * @0x0d2e10 str r8, [r0] -> instance array append
 * @0x0d2e14 str r3, [r7, #0x4] -> instance array append
 * @0x0d2e18 b 0xd2dd8 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x154> @ imm = #-0x48 -> instance array append
 * @0x0d2e1c mov r6, #0 -> instance array append
 * @0x0d2e20 ldr r0, [r7, #0xc] -> instance array append
 * @0x0d2e24 mov r4, r6 -> instance array append
 * @0x0d2e28 b 0xd2dd4 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x150> @ imm = #-0x5c -> instance array append
 * @0x0d2e2c ldr r6, [r7, #0x8] -> instance array growth and reset
 * @0x0d2e30 add r6, r12, r6 -> instance array growth and reset
 * @0x0d2e34 cmp r12, r6 -> instance array growth and reset
 * @0x0d2e38 beq 0xd2e04 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x180> @ imm = #-0x3c -> instance array growth and reset
 * @0x0d2e3c cmp r6, #0 -> instance array growth and reset
 * @0x0d2e40 bne 0xd2e88 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x204> @ imm = #0x40 -> instance array growth and reset
 * @0x0d2e44 cmp r0, #0 -> instance array growth and reset
 * @0x0d2e48 beq 0xd2ebc <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x238> @ imm = #0x6c -> instance array growth and reset
 * @0x0d2e4c bl 0x27c2d0 <_ZN13MemoryManager4FreeEPKv> @ imm = #0x1a947c -> instance array growth and reset
 * @0x0d2e50 mov r4, r6 -> instance array growth and reset
 * @0x0d2e54 mov r3, #1 -> instance array growth and reset
 * @0x0d2e58 mov r0, r6 -> instance array growth and reset
 * @0x0d2e5c str r6, [r7, #0xc] -> instance array growth and reset
 * @0x0d2e60 str r6, [r7] -> instance array growth and reset
 * @0x0d2e64 b 0xd2e10 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x18c> @ imm = #-0x5c -> instance array growth and reset
 * @0x0d2e68 cmp r1, r12 -> global array append
 * @0x0d2e6c movne r4, r1 -> global array append
 * @0x0d2e70 beq 0xd2ee4 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x260> @ imm = #0x6c -> global array append
 * @0x0d2e74 ldr r2, [r5, #0xc] -> global array append
 * @0x0d2e78 add r3, r4, #1 -> global array append
 * @0x0d2e7c str r8, [r2, r4, lsl #2] -> global array append
 * @0x0d2e80 str r3, [r5, #0x4] -> global array append
 * @0x0d2e84 b 0xd2cbc <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x38> @ imm = #-0x1d0 -> global array append
 * @0x0d2e88 lsls r1, r6, #2 -> instance array reallocation
 * @0x0d2e8c beq 0xd2ebc <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x238> @ imm = #0x28 -> instance array reallocation
 * @0x0d2e90 ldr r2, [pc, #0x84]         @ 0xd2f1c <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x298> -> instance array reallocation
 * @0x0d2e94 mov r3, #0 -> instance array reallocation
 * @0x0d2e98 str r3, [sp] -> instance array reallocation
 * @0x0d2e9c movw r3, #0x11b -> instance array reallocation
 * @0x0d2ea0 add r2, pc, r2 -> instance array reallocation
 * @0x0d2ea4 bl 0x27cedc <_ZN13MemoryManager7ReAllocEPvjPKcib> @ imm = #0x1aa030 -> instance array reallocation
 * @0x0d2ea8 ldr r4, [r7, #0x4] -> instance array reallocation
 * @0x0d2eac add r3, r4, #1 -> instance array reallocation
 * @0x0d2eb0 str r0, [r7, #0xc] -> instance array reallocation
 * @0x0d2eb4 add r0, r0, r4, lsl #2 -> instance array reallocation
 * @0x0d2eb8 b 0xd2e60 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x1dc> @ imm = #-0x60 -> instance array reallocation
 * @0x0d2ebc bl 0x27c2d0 <_ZN13MemoryManager4FreeEPKv> @ imm = #0x1a940c -> instance array free/reset
 * @0x0d2ec0 mov r3, #0 -> instance array free/reset
 * @0x0d2ec4 mov r0, r3 -> instance array free/reset
 * @0x0d2ec8 str r3, [r7, #0xc] -> instance array free/reset
 * @0x0d2ecc mov r4, r3 -> instance array free/reset
 * @0x0d2ed0 mov r3, #1 -> instance array free/reset
 * @0x0d2ed4 b 0xd2e60 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x1dc> @ imm = #-0x7c -> instance array free/reset
 * @0x0d2ed8 mov r7, r3 -> global empty-slot store
 * @0x0d2edc mov r4, r7 -> global empty-slot store
 * @0x0d2ee0 b 0xd2d58 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0xd4> @ imm = #-0x190 -> global empty-slot store
 * @0x0d2ee4 ldr r3, [r5, #0x8] -> global array resize and live reload
 * @0x0d2ee8 mov r0, r5 -> global array resize and live reload
 * @0x0d2eec add r1, r1, r3 -> global array resize and live reload
 * @0x0d2ef0 bl 0xd1b3c <_ZN18cARRAY_OF_POINTERS9setLengthEi> @ imm = #-0x13bc -> global array resize and live reload
 * @0x0d2ef4 ldr r4, [r5, #0x4] -> global array resize and live reload
 * @0x0d2ef8 b 0xd2e74 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x1f0> @ imm = #-0x8c -> global array resize and live reload
 * @0x0d2efc mov r4, r6 -> instance empty-slot index setup
 * @0x0d2f00 b 0xd2dd4 <_Z38Code_Variable_FindAlloc_Slot_From_NameP12YYObjectBasePKc+0x150> @ imm = #-0x134 -> instance empty-slot index setup
 */

int Code_Variable_FindAlloc_Slot_From_Name(YYObjectBase *self, const char *name) {
    uint32_t copiedNameWord = 0u;
    uint32_t instanceTable = 0u;
    uint32_t instanceWord00 = 0u;
    uint32_t instanceWord04 = 0u;
    uint32_t instanceNames = 0u;
    uint32_t instanceCursor = 0u;
    uint32_t instanceFirstWord = 0u;
    uint32_t instanceIndex = 0u;
    uint32_t instanceByteOffset = 0u;
    uint32_t instanceEntryAddress = 0u;
    uint32_t instanceGrowthWord = 0u;
    uint32_t instanceNewCapacity = 0u;
    uint32_t instanceNewBytes = 0u;
    uint32_t instanceNewCount = 0u;
    uint32_t instanceMapCell = 0u;
    uint32_t instanceMapAddress = 0u;
    uint32_t globalTable = 0u;
    uint32_t globalWord00 = 0u;
    uint32_t globalWord04 = 0u;
    uint32_t globalWord08 = 0u;
    uint32_t globalNames = 0u;
    uint32_t globalCursor = 0u;
    uint32_t globalFirstWord = 0u;
    uint32_t globalIndex = 0u;
    uint32_t globalByteOffset = 0u;
    uint32_t globalEntryAddress = 0u;
    uint32_t globalNewLength = 0u;
    uint32_t globalNewCount = 0u;
    int slotResult = -1;

    /* @0xd2c84..0xd2ca4: the GOT-relative g_pGlobal read precedes the
     * identity compare; the GC guard is not read on the non-global path. */
    const uint32_t globalCell = static_cast<uint32_t>(
        reinterpret_cast<uintptr_t>(&gc_object_state::globalWord));
    const uint32_t globalObjectWord = object_wire::read(globalCell, 0u);
    bool useInstanceNames = object_wire::address(self) != globalObjectWord;
    if (!useInstanceNames) {
        /* @0xd2cc8..0xd2cd4: exactly one byte load, only for self==global. */
        useInstanceNames = g_fJSGarbageCollection != 0u;
    }

    if (useInstanceNames) {
        /* @0xd2cb0..0xd2cc4: direct local helper, signed-negative miss,
         * otherwise return its slot unchanged. @0xd2cd8 loops to this same
         * BL when the global object is in GC mode. */
        slotResult = Code_Variable_Find_Slot_From_Local_Name(name);
        if (slotResult >= 0) {
            return slotResult;
        }

        /* @0xd2d60..0xd2d64: duplicate only after the local lookup misses. */
        copiedNameWord = object_wire::address(YYStrDup(name));
        instanceTable = object_wire::address(g_VarNamesInstance);
        /* @0xd2d70 then @0xd2d74: preserve raw read order and offsets. */
        instanceWord04 = object_wire::read(instanceTable, 0x04u);
        instanceWord00 = object_wire::read(instanceTable, 0x00u);

        if (!arm_signed_less(0u, instanceWord04)) {
            /* @0xd2d80: conditional raw +0x0c read when +0x04 <= 0. */
            instanceNames = object_wire::read(instanceTable, 0x0cu);
        } else if (!arm_signed_less(0u, instanceWord00)) {
            /* @0xd2e1c..0xd2e28: nonpositive +0x00 takes index zero
             * without a +0x04 update. */
            instanceNames = object_wire::read(instanceTable, 0x0cu);
            object_wire::write(instanceNames, 0u, copiedNameWord);
            instanceIndex = 0u;
            goto instance_commit;
        } else {
            /* @0xd2d90..0xd2da8: read the first pointer, and only then
             * enter the post-indexed scan or the empty-first-slot path. */
            instanceNames = object_wire::read(instanceTable, 0x0cu);
            instanceFirstWord = object_wire::read(instanceNames, 0u);
            if (instanceFirstWord == 0u) {
                object_wire::write(instanceNames, 0u, copiedNameWord);
                instanceIndex = 0u;
                goto instance_commit;
            }

            instanceCursor = instanceNames;
            instanceIndex = 0u;
            for (;;) {
                /* @0xd2db8 increments before testing the raw +0x04 word;
                 * @0xd2dc0 forms the 32-bit byte offset before the branch. */
                instanceIndex += 1u;
                instanceByteOffset = instanceIndex << 2;
                if (instanceIndex == instanceWord04) {
                    break; // @0xd2dc4 -> shared +0x00/+0x04 path
                }
                if (instanceIndex == instanceWord00) {
                    /* @0xd2dc8..0xd2dd4: full-array index is still stored. */
                    object_wire::write(instanceNames, instanceByteOffset, copiedNameWord);
                    goto instance_commit;
                }

                /* @0xd2dac: increment cursor by one word before the read. */
                instanceCursor += 4u;
                if (object_wire::read(instanceCursor, 0u) == 0u) {
                    /* @0xd2db0..0xd2dd4: stop at the first null slot. */
                    object_wire::write(instanceNames, instanceByteOffset, copiedNameWord);
                    goto instance_commit;
                }
            }
        }

        /* @0xd2dfc..0xd2e18: on count/capacity inequality append at the
         * raw +0x04 index, publish the pointer first, then update +0x04. */
        if (instanceWord04 != instanceWord00) {
            instanceIndex = instanceWord04;
            instanceByteOffset = instanceIndex << 2;
            instanceEntryAddress = instanceNames + instanceByteOffset;
            instanceNewCount = instanceWord04 + 1u;
            object_wire::write(instanceEntryAddress, 0u, copiedNameWord);
            object_wire::write(instanceTable, 0x04u, instanceNewCount);
            goto instance_commit;
        }

        /* @0xd2e2c..0xd2e40: +0x08 is consumed raw as the growth addend;
         * equal-to-count bypasses reallocation and still appends. */
        instanceGrowthWord = object_wire::read(instanceTable, 0x08u);
        instanceNewCapacity = instanceWord04 + instanceGrowthWord;
        if (instanceNewCapacity == instanceWord04) {
            instanceIndex = instanceWord04;
            instanceByteOffset = instanceIndex << 2;
            instanceEntryAddress = instanceNames + instanceByteOffset;
            instanceNewCount = instanceWord04 + 1u;
            object_wire::write(instanceEntryAddress, 0u, copiedNameWord);
            object_wire::write(instanceTable, 0x04u, instanceNewCount);
            goto instance_commit;
        }

        instanceNewBytes = instanceNewCapacity << 2;
        if (instanceNewCapacity == 0u && instanceNames != 0u) {
            /* @0xd2e44..0xd2e5c: this Free call site is distinct from the
             * shared reset call below; both paths then publish +0xc before +0. */
            MemoryManager::Free(reinterpret_cast<const void *>(
                static_cast<uintptr_t>(instanceNames)));
        } else if (instanceNewCapacity == 0u || instanceNewBytes == 0u) {
            /* @0xd2e88..0xd2ebc: zero +0x00 or a shifted-size zero reaches
             * the second original Free call site, including a null pointer. */
            MemoryManager::Free(reinterpret_cast<const void *>(
                static_cast<uintptr_t>(instanceNames)));
        } else {
            /* @0xd2e88..0xd2ea4: ReAlloc(old, newCapacity<<2, source, 283,
             * false); the fifth argument is the zero word stored at [sp]. */
            void *resizedNames = MemoryManager::ReAlloc(
                reinterpret_cast<void *>(static_cast<uintptr_t>(instanceNames)),
                instanceNewBytes, kCodeVariableFindAllocSource, 283, false);
            /* @0xd2ea8: +0x04 is read again after the allocator call. */
            instanceWord04 = object_wire::read(instanceTable, 0x04u);
            instanceIndex = instanceWord04;
            instanceNewCount = instanceWord04 + 1u;
            instanceNames = object_wire::address(resizedNames);
            object_wire::write(instanceTable, 0x0cu, instanceNames);
            instanceByteOffset = instanceWord04 << 2;
            instanceEntryAddress = instanceNames + instanceByteOffset;
            /* @0xd2e60 then @0xd2e10/@0xd2e14: capacity, element, count. */
            object_wire::write(instanceTable, 0x00u, instanceNewCapacity);
            object_wire::write(instanceEntryAddress, 0u, copiedNameWord);
            object_wire::write(instanceTable, 0x04u, instanceNewCount);
            goto instance_commit;
        }

        /* @0xd2e5c/@0xd2e60 or @0xd2ec8/@0xd2e60: keep the original
         * zero-address store path and raw +0x00 word, including shifted-size
         * wrap cases; no null check is added before the element store. */
        object_wire::write(instanceTable, 0x0cu, 0u);
        instanceIndex = 0u;
        object_wire::write(instanceTable, 0x00u, instanceNewCapacity);
        object_wire::write(0u, 0u, copiedNameWord);
        object_wire::write(instanceTable, 0x04u, 1u);

instance_commit:
        /* @0xd2dd8..0xd2dec: reload g_instanceVarLookup after the array
         * write, then call the one direct CHashMap Insert edge. */
        instanceMapCell = object_wire::address(g_instanceVarLookup);
        instanceMapAddress = object_wire::read(instanceMapCell, 0u);
        reinterpret_cast<CHashMap<const char *, int, 7> *>(
            static_cast<uintptr_t>(instanceMapAddress))->Insert(
                reinterpret_cast<const char *>(static_cast<uintptr_t>(copiedNameWord)),
                static_cast<int32_t>(instanceIndex));
        /* @0xd2df0..0xd2df8: return the raw index; Insert's result is ignored. */
        return static_cast<int32_t>(instanceIndex);
    }

    /* @0xd2cdc..0xd2ce4: only the global path calls this helper; a signed
     * nonnegative result passes through without allocation. */
    slotResult = Code_Variable_Find_Slot_From_Global_Name(name);
    if (slotResult >= 0) {
        return slotResult;
    }

    /* @0xd2ce8..0xd2cec: duplicate after the global-name lookup misses. */
    copiedNameWord = object_wire::address(YYStrDup(name));
    globalTable = object_wire::address(g_VarNamesGlobal);
    /* @0xd2cf8 then @0xd2cfc: raw +0x04 read precedes raw +0x00. */
    globalWord04 = object_wire::read(globalTable, 0x04u);
    globalWord00 = object_wire::read(globalTable, 0x00u);

    if (arm_signed_less(0u, globalWord04)) {
        /* @0xd2d10: this pointer-word read occurs only when +0x04 > 0. */
        globalNames = object_wire::read(globalTable, 0x0cu);
        if (arm_signed_less(0u, globalWord00)) {
            /* @0xd2d18..0xd2d2c: positive +0x00 scans; an empty first
             * pointer stores at index zero and returns without count update. */
            globalFirstWord = object_wire::read(globalNames, 0u);
            if (globalFirstWord == 0u) {
                object_wire::write(globalNames, 0u, copiedNameWord);
                return 0;
            }

            globalCursor = globalNames;
            globalIndex = 0u;
            for (;;) {
                /* @0xd2d3c..0xd2d48: increment index, compare to +0x04,
                 * then form the original four-byte array offset. */
                globalIndex += 1u;
                globalByteOffset = globalIndex << 2;
                if (globalIndex == globalWord04) {
                    break; // @0xd2d48 -> global append/grow decision
                }
                if (globalIndex == globalWord00) {
                    /* @0xd2d4c..0xd2d58: +0x00 boundary is stored as-is. */
                    object_wire::write(globalNames, globalByteOffset, copiedNameWord);
                    return static_cast<int32_t>(globalIndex);
                }

                /* @0xd2d30: post-index by four bytes before testing the word. */
                globalCursor += 4u;
                if (object_wire::read(globalCursor, 0u) == 0u) {
                    /* @0xd2d34..0xd2d58: first hole stores and returns;
                     * the global +0x04 word is not incremented here. */
                    object_wire::write(globalNames, globalByteOffset, copiedNameWord);
                    return static_cast<int32_t>(globalIndex);
                }
            }
        } else {
            /* @0xd2d14 then @0xd2edc: nonpositive +0x00 stores index zero. */
            globalIndex = 0u;
            object_wire::write(globalNames, 0u, copiedNameWord);
            return 0;
        }
    }

    /* @0xd2e68..0xd2e84: a non-equal +0x04/+0x00 pair appends at +0x04;
     * if equal, call setLength and re-read both live fields in original order. */
    if (globalWord04 != globalWord00) {
        globalIndex = globalWord04;
        globalNames = object_wire::read(globalTable, 0x0cu);
        globalNewCount = globalIndex + 1u;
        globalByteOffset = globalIndex << 2;
        object_wire::write(globalNames, globalByteOffset, copiedNameWord);
        object_wire::write(globalTable, 0x04u, globalNewCount);
        return static_cast<int32_t>(globalIndex);
    }

    globalWord08 = object_wire::read(globalTable, 0x08u);
    globalNewLength = globalWord04 + globalWord08;
    reinterpret_cast<cARRAY_OF_POINTERS *>(static_cast<uintptr_t>(globalTable))
        ->setLength(static_cast<int32_t>(globalNewLength));
    /* @0xd2ef4: re-read +0x04 after setLength, then read +0x0c in d2e74. */
    globalWord04 = object_wire::read(globalTable, 0x04u);
    globalIndex = globalWord04;
    globalNames = object_wire::read(globalTable, 0x0cu);
    globalNewCount = globalWord04 + 1u;
    globalByteOffset = globalWord04 << 2;
    globalEntryAddress = globalNames + globalByteOffset;
    object_wire::write(globalEntryAddress, 0u, copiedNameWord);
    object_wire::write(globalTable, 0x04u, globalNewCount);
    return static_cast<int32_t>(globalIndex);
}

/* Original instruction-to-source map; exact opcode text is in original-words.tsv.
 * @0xd2f20 cmn r1, #6 -> selector dispatch and raw return
 * @0xd2f24 push {r4, r5, r6, r7, r8, r9, r10, r11, lr} -> selector dispatch and raw return
 * @0xd2f28 mov r9, r2 -> selector dispatch and raw return
 * @0xd2f2c sub sp, sp, #12 -> selector dispatch and raw return
 * @0xd2f30 mov r4, r0 -> selector dispatch and raw return
 * @0xd2f34 beq 0xd3080 <_Z22Code_Variable_Find_SetPKcii+0x160> @ imm = #0x144 -> selector dispatch and raw return
 * @0xd2f38 cmn r1, #5 -> selector dispatch and raw return
 * @0xd2f3c beq 0xd309c <_Z22Code_Variable_Find_SetPKcii+0x17c> @ imm = #0x158 -> selector dispatch and raw return
 * @0xd2f40 cmn r1, #1 -> selector dispatch and raw return
 * @0xd2f44 beq 0xd2f58 <_Z22Code_Variable_Find_SetPKcii+0x38> @ imm = #0xc -> selector dispatch and raw return
 * @0xd2f48 add r9, r9, #99328 -> selector dispatch and raw return
 * @0xd2f4c add r0, r9, #672 -> selector dispatch and raw return
 * @0xd2f50 add sp, sp, #12 -> selector dispatch and raw return
 * @0xd2f54 pop {r4, r5, r6, r7, r8, r9, r10, r11, pc} -> selector dispatch and raw return
 * @0xd2f58 ldr r5, [pc, #0x2cc]        @ 0xd322c <_Z22Code_Variable_Find_SetPKcii+0x30c> -> instance-name bound gate
 * @0xd2f5c ldr r5, [pc, r5] -> instance-name bound gate
 * @0xd2f60 ldr r3, [r5] -> instance-name bound gate
 * @0xd2f64 cmp r2, r3 -> instance-name bound gate
 * @0xd2f68 blt 0xd31e8 <_Z22Code_Variable_Find_SetPKcii+0x2c8> @ imm = #0x278 -> instance-name bound gate
 * @0xd2f6c mov r0, r4 -> map count gate and initial hash probe
 * @0xd2f70 bl 0xdb8c8 <_Z8YYStrDupPKc> @ imm = #0x8950 -> map count gate and initial hash probe
 * @0xd2f74 ldr r3, [pc, #0x2b4]        @ 0xd3230 <_Z22Code_Variable_Find_SetPKcii+0x310> -> map count gate and initial hash probe
 * @0xd2f78 ldr r3, [pc, r3] -> map count gate and initial hash probe
 * @0xd2f7c ldr r3, [r3] -> map count gate and initial hash probe
 * @0xd2f80 str r3, [sp, #0x4] -> map count gate and initial hash probe
 * @0xd2f84 ldr r12, [sp, #0x4] -> map count gate and initial hash probe
 * @0xd2f88 ldr r3, [r3, #0x4] -> map count gate and initial hash probe
 * @0xd2f8c ldr r2, [r12, #0xc] -> map count gate and initial hash probe
 * @0xd2f90 cmp r3, r2 -> map count gate and initial hash probe
 * @0xd2f94 mov r8, r0 -> map count gate and initial hash probe
 * @0xd2f98 bgt 0xd30d8 <_Z22Code_Variable_Find_SetPKcii+0x1b8> @ imm = #0x138 -> map count gate and initial hash probe
 * @0xd2f9c ldr r12, [sp, #0x4] -> map count gate and initial hash probe
 * @0xd2fa0 add r3, r3, #1 -> map count gate and initial hash probe
 * @0xd2fa4 mov r0, r8 -> map count gate and initial hash probe
 * @0xd2fa8 str r3, [r12, #0x4] -> map count gate and initial hash probe
 * @0xd2fac bl 0x1eeb88 <_Z21CHashMapCalculateHashIPKcEjT_> @ imm = #0x11bbd4 -> map count gate and initial hash probe
 * @0xd2fb0 ldr r12, [sp, #0x4] -> map count gate and initial hash probe
 * @0xd2fb4 ldr r5, [r12, #0x8] -> map count gate and initial hash probe
 * @0xd2fb8 ldr r10, [r12, #0x10] -> map count gate and initial hash probe
 * @0xd2fbc bic r0, r0, #-2147483648 -> map count gate and initial hash probe
 * @0xd2fc0 and r3, r0, r5 -> map count gate and initial hash probe
 * @0xd2fc4 add r1, r3, r3, lsl #1 -> map count gate and initial hash probe
 * @0xd2fc8 add r1, r10, r1, lsl #2 -> map count gate and initial hash probe
 * @0xd2fcc ldr r12, [r1, #0x8] -> map count gate and initial hash probe
 * @0xd2fd0 cmp r12, #0 -> map count gate and initial hash probe
 * @0xd2fd4 beq 0xd30c4 <_Z22Code_Variable_Find_SetPKcii+0x1a4> @ imm = #0xe8 -> map count gate and initial hash probe
 * @0xd2fd8 ldr r2, [sp, #0x4] -> Robin-Hood probe, swap, and duplicate update
 * @0xd2fdc mov r6, #0 -> Robin-Hood probe, swap, and duplicate update
 * @0xd2fe0 ldr r11, [r2] -> Robin-Hood probe, swap, and duplicate update
 * @0xd2fe4 mov r2, r9 -> Robin-Hood probe, swap, and duplicate update
 * @0xd2fe8 b 0xd302c <_Z22Code_Variable_Find_SetPKcii+0x10c> @ imm = #0x3c -> Robin-Hood probe, swap, and duplicate update
 * @0xd2fec ldr r7, [r1] -> Robin-Hood probe, swap, and duplicate update
 * @0xd2ff0 ldr r6, [r1, #0x4] -> Robin-Hood probe, swap, and duplicate update
 * @0xd2ff4 str r0, [r1, #0x8] -> Robin-Hood probe, swap, and duplicate update
 * @0xd2ff8 mov r0, r12 -> Robin-Hood probe, swap, and duplicate update
 * @0xd2ffc str r8, [r1] -> Robin-Hood probe, swap, and duplicate update
 * @0xd3000 mov r8, r7 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3004 str r2, [r1, #0x4] -> Robin-Hood probe, swap, and duplicate update
 * @0xd3008 mov r2, r6 -> Robin-Hood probe, swap, and duplicate update
 * @0xd300c add r3, r3, #1 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3010 add r6, r4, #1 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3014 and r3, r3, r5 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3018 add r1, r3, r3, lsl #1 -> Robin-Hood probe, swap, and duplicate update
 * @0xd301c add r1, r10, r1, lsl #2 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3020 ldr r12, [r1, #0x8] -> Robin-Hood probe, swap, and duplicate update
 * @0xd3024 cmp r12, #0 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3028 beq 0xd30c8 <_Z22Code_Variable_Find_SetPKcii+0x1a8> @ imm = #0x98 -> Robin-Hood probe, swap, and duplicate update
 * @0xd302c add r4, r11, r3 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3030 and r7, r12, r5 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3034 rsb r4, r7, r4 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3038 and r4, r4, r5 -> Robin-Hood probe, swap, and duplicate update
 * @0xd303c cmp r4, r6 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3040 blt 0xd2fec <_Z22Code_Variable_Find_SetPKcii+0xcc> @ imm = #-0x5c -> Robin-Hood probe, swap, and duplicate update
 * @0xd3044 movne r4, r6 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3048 bne 0xd300c <_Z22Code_Variable_Find_SetPKcii+0xec> @ imm = #-0x44 -> Robin-Hood probe, swap, and duplicate update
 * @0xd304c cmp r12, r0 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3050 bne 0xd300c <_Z22Code_Variable_Find_SetPKcii+0xec> @ imm = #-0x4c -> Robin-Hood probe, swap, and duplicate update
 * @0xd3054 ldr r6, [r1] -> Robin-Hood probe, swap, and duplicate update
 * @0xd3058 cmp r8, r6 -> Robin-Hood probe, swap, and duplicate update
 * @0xd305c bne 0xd300c <_Z22Code_Variable_Find_SetPKcii+0xec> @ imm = #-0x58 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3060 ldr r0, [sp, #0x4] -> Robin-Hood probe, swap, and duplicate update
 * @0xd3064 ldr r3, [r0, #0x4] -> Robin-Hood probe, swap, and duplicate update
 * @0xd3068 str r8, [r1] -> Robin-Hood probe, swap, and duplicate update
 * @0xd306c str r2, [r1, #0x4] -> Robin-Hood probe, swap, and duplicate update
 * @0xd3070 sub r3, r3, #1 -> Robin-Hood probe, swap, and duplicate update
 * @0xd3074 str r12, [r1, #0x8] -> Robin-Hood probe, swap, and duplicate update
 * @0xd3078 str r3, [r0, #0x4] -> Robin-Hood probe, swap, and duplicate update
 * @0xd307c b 0xd2f48 <_Z22Code_Variable_Find_SetPKcii+0x28> @ imm = #-0x13c -> Robin-Hood probe, swap, and duplicate update
 * @0xd3080 bl 0xd2054 <_Z40Code_Variable_Find_Slot_From_Global_NamePKc> @ imm = #-0x1034 -> global/local helper lookup and return
 * @0xd3084 cmp r0, #0 -> global/local helper lookup and return
 * @0xd3088 blt 0xd3208 <_Z22Code_Variable_Find_SetPKcii+0x2e8> @ imm = #0x178 -> global/local helper lookup and return
 * @0xd308c add r0, r0, #99328 -> global/local helper lookup and return
 * @0xd3090 add r0, r0, #672 -> global/local helper lookup and return
 * @0xd3094 add sp, sp, #12 -> global/local helper lookup and return
 * @0xd3098 pop {r4, r5, r6, r7, r8, r9, r10, r11, pc} -> global/local helper lookup and return
 * @0xd309c bl 0xdb8c8 <_Z8YYStrDupPKc> @ imm = #0x8824 -> global-name array write
 * @0xd30a0 ldr r3, [pc, #0x18c]        @ 0xd3234 <_Z22Code_Variable_Find_SetPKcii+0x314> -> global-name array write
 * @0xd30a4 ldr r3, [pc, r3] -> global-name array write
 * @0xd30a8 ldr r2, [r3, #0x4] -> global-name array write
 * @0xd30ac ldr r1, [r3, #0xc] -> global-name array write
 * @0xd30b0 cmp r9, r2 -> global-name array write
 * @0xd30b4 addge r2, r9, #1 -> global-name array write
 * @0xd30b8 str r0, [r1, r9, lsl #2] -> global-name array write
 * @0xd30bc str r2, [r3, #0x4] -> global-name array write
 * @0xd30c0 b 0xd2f48 <_Z22Code_Variable_Find_SetPKcii+0x28> @ imm = #-0x180 -> global-name array write
 * @0xd30c4 mov r2, r9 -> empty-bucket insert
 * @0xd30c8 str r8, [r1] -> empty-bucket insert
 * @0xd30cc str r2, [r1, #0x4] -> empty-bucket insert
 * @0xd30d0 str r0, [r1, #0x8] -> empty-bucket insert
 * @0xd30d4 b 0xd2f48 <_Z22Code_Variable_Find_SetPKcii+0x28> @ imm = #-0x194 -> empty-bucket insert
 * @0xd30d8 ldr r7, [r12] -> map table allocation and hash clearing
 * @0xd30dc mov r3, #1 -> map table allocation and hash clearing
 * @0xd30e0 ldr r1, [pc, #0x150]        @ 0xd3238 <_Z22Code_Variable_Find_SetPKcii+0x318> -> map table allocation and hash clearing
 * @0xd30e4 mov r2, #70 -> map table allocation and hash clearing
 * @0xd30e8 ldr r6, [r12, #0x10] -> map table allocation and hash clearing
 * @0xd30ec lsl r0, r7, r3 -> map table allocation and hash clearing
 * @0xd30f0 add r1, pc, r1 -> map table allocation and hash clearing
 * @0xd30f4 add r4, r0, r7, lsl #2 -> map table allocation and hash clearing
 * @0xd30f8 str r0, [r12] -> map table allocation and hash clearing
 * @0xd30fc sub r0, r0, #1 -> map table allocation and hash clearing
 * @0xd3100 str r0, [r12, #0x8] -> map table allocation and hash clearing
 * @0xd3104 lsl r4, r4, #2 -> map table allocation and hash clearing
 * @0xd3108 mov r0, r4 -> map table allocation and hash clearing
 * @0xd310c bl 0x27ce78 <_ZN13MemoryManager5AllocEjPKcib> @ imm = #0x1a9d64 -> map table allocation and hash clearing
 * @0xd3110 ldr r12, [sp, #0x4] -> map table allocation and hash clearing
 * @0xd3114 mov r2, r4 -> map table allocation and hash clearing
 * @0xd3118 mov r1, #0 -> map table allocation and hash clearing
 * @0xd311c str r0, [r12, #0x10] -> map table allocation and hash clearing
 * @0xd3120 bl 0xb65b0 <memset@plt>    @ imm = #-0x1cb78 -> map table allocation and hash clearing
 * @0xd3124 ldr r12, [sp, #0x4] -> map table allocation and hash clearing
 * @0xd3128 vldr s15, [pc, #248]         @ 0xd3228 <_Z22Code_Variable_Find_SetPKcii+0x308> -> map table allocation and hash clearing
 * @0xd312c mov r1, #0 -> map table allocation and hash clearing
 * @0xd3130 ldr r2, [r12] -> map table allocation and hash clearing
 * @0xd3134 str r1, [r12, #0x4] -> map table allocation and hash clearing
 * @0xd3138 cmp r2, r1 -> map table allocation and hash clearing
 * @0xd313c vmov s13, r2 -> map table allocation and hash clearing
 * @0xd3140 vcvt.f32.s32 s14, s13 -> map table allocation and hash clearing
 * @0xd3144 vmul.f32 s15, s14, s15 -> map table allocation and hash clearing
 * @0xd3148 vcvt.s32.f32 s15, s15 -> map table allocation and hash clearing
 * @0xd314c vstr s15, [r12, #12] -> map table allocation and hash clearing
 * @0xd3150 ble 0xd3174 <_Z22Code_Variable_Find_SetPKcii+0x254> @ imm = #0x1c -> map table allocation and hash clearing
 * @0xd3154 ldr r12, [sp, #0x4] -> map table allocation and hash clearing
 * @0xd3158 add r2, r2, r2, lsl #1 -> map table allocation and hash clearing
 * @0xd315c ldr r3, [r12, #0x10] -> map table allocation and hash clearing
 * @0xd3160 add r2, r3, r2, lsl #2 -> map table allocation and hash clearing
 * @0xd3164 str r1, [r3, #0x8] -> map table allocation and hash clearing
 * @0xd3168 add r3, r3, #12 -> map table allocation and hash clearing
 * @0xd316c cmp r3, r2 -> map table allocation and hash clearing
 * @0xd3170 bne 0xd3164 <_Z22Code_Variable_Find_SetPKcii+0x244> @ imm = #-0x14 -> map table allocation and hash clearing
 * @0xd3174 cmp r7, #0 -> map table allocation and hash clearing
 * @0xd3178 ble 0xd31b0 <_Z22Code_Variable_Find_SetPKcii+0x290> @ imm = #0x30 -> old-table rehash, free, and threshold reload
 * @0xd317c ldr r10, [sp, #0x4] -> old-table rehash, free, and threshold reload
 * @0xd3180 mov r4, r6 -> old-table rehash, free, and threshold reload
 * @0xd3184 mov r5, #0 -> old-table rehash, free, and threshold reload
 * @0xd3188 ldr r3, [r4, #0x8] -> old-table rehash, free, and threshold reload
 * @0xd318c mov r0, r10 -> old-table rehash, free, and threshold reload
 * @0xd3190 add r5, r5, #1 -> old-table rehash, free, and threshold reload
 * @0xd3194 cmp r3, #0 -> old-table rehash, free, and threshold reload
 * @0xd3198 ble 0xd31a4 <_Z22Code_Variable_Find_SetPKcii+0x284> @ imm = #0x4 -> old-table rehash, free, and threshold reload
 * @0xd319c ldm r4, {r1, r2} -> old-table rehash, free, and threshold reload
 * @0xd31a0 bl 0xd261c <_ZN8CHashMapIPKciLi7EE6InsertES1_i> @ imm = #-0xb8c -> old-table rehash, free, and threshold reload
 * @0xd31a4 cmp r5, r7 -> old-table rehash, free, and threshold reload
 * @0xd31a8 add r4, r4, #12 -> old-table rehash, free, and threshold reload
 * @0xd31ac bne 0xd3188 <_Z22Code_Variable_Find_SetPKcii+0x268> @ imm = #-0x2c -> old-table rehash, free, and threshold reload
 * @0xd31b0 mov r0, r6 -> old-table rehash, free, and threshold reload
 * @0xd31b4 bl 0x27c2d0 <_ZN13MemoryManager4FreeEPKv> @ imm = #0x1a9114 -> old-table rehash, free, and threshold reload
 * @0xd31b8 ldr r12, [sp, #0x4] -> old-table rehash, free, and threshold reload
 * @0xd31bc vldr s15, [pc, #100]         @ 0xd3228 <_Z22Code_Variable_Find_SetPKcii+0x308> -> old-table rehash, free, and threshold reload
 * @0xd31c0 ldr r12, [r12] -> old-table rehash, free, and threshold reload
 * @0xd31c4 str r12, [sp] -> old-table rehash, free, and threshold reload
 * @0xd31c8 vldr s13, [sp] -> old-table rehash, free, and threshold reload
 * @0xd31cc vcvt.f32.s32 s14, s13 -> old-table rehash, free, and threshold reload
 * @0xd31d0 ldr r12, [sp, #0x4] -> old-table rehash, free, and threshold reload
 * @0xd31d4 ldr r3, [r12, #0x4] -> old-table rehash, free, and threshold reload
 * @0xd31d8 vmul.f32 s15, s14, s15 -> old-table rehash, free, and threshold reload
 * @0xd31dc vcvt.s32.f32 s15, s15 -> old-table rehash, free, and threshold reload
 * @0xd31e0 vstr s15, [r12, #12] -> old-table rehash, free, and threshold reload
 * @0xd31e4 b 0xd2f9c <_Z22Code_Variable_Find_SetPKcii+0x7c> @ imm = #-0x250 -> old-table rehash, free, and threshold reload
 * @0xd31e8 bl 0xdb8c8 <_Z8YYStrDupPKc> @ imm = #0x86d8 -> instance-name array write
 * @0xd31ec ldr r3, [r5, #0x4] -> instance-name array write
 * @0xd31f0 ldr r2, [r5, #0xc] -> instance-name array write
 * @0xd31f4 cmp r9, r3 -> instance-name array write
 * @0xd31f8 addge r3, r9, #1 -> instance-name array write
 * @0xd31fc str r0, [r2, r9, lsl #2] -> instance-name array write
 * @0xd3200 str r3, [r5, #0x4] -> instance-name array write
 * @0xd3204 b 0xd2f6c <_Z22Code_Variable_Find_SetPKcii+0x4c> @ imm = #-0x2a0 -> instance-name array write
 * @0xd3208 mov r0, r4 -> local lookup fallback and built-in tail branch
 * @0xd320c bl 0xd1f74 <_Z39Code_Variable_Find_Slot_From_Local_NamePKc> @ imm = #-0x12a0 -> local lookup fallback and built-in tail branch
 * @0xd3210 cmp r0, #0 -> local lookup fallback and built-in tail branch
 * @0xd3214 bge 0xd308c <_Z22Code_Variable_Find_SetPKcii+0x16c> @ imm = #-0x190 -> local lookup fallback and built-in tail branch
 * @0xd3218 mov r0, r4 -> local lookup fallback and built-in tail branch
 * @0xd321c add sp, sp, #12 -> local lookup fallback and built-in tail branch
 * @0xd3220 pop {r4, r5, r6, r7, r8, r9, r10, r11, lr} -> local lookup fallback and built-in tail branch
 * @0xd3224 b 0x1f3a5c <_Z21Variable_BuiltIn_FindPKc> @ imm = #0x120830 -> local lookup fallback and built-in tail branch
 */

int Code_Variable_Find_Set(const char *name, int selector, int index) {
    const uint32_t indexWord = static_cast<uint32_t>(index);

    /* @0xd2f20..0xd2f54: only selectors -6, -5, and -1 take table paths;
     * every other raw selector returns the two-add index expression. */
    if (selector == -6) {
        int found = Code_Variable_Find_Slot_From_Global_Name(name);
        if (found >= 0) {
            uint32_t resultWord = static_cast<uint32_t>(found) + 99328u;
            resultWord += 672u;
            return static_cast<int32_t>(resultWord);
        }
        found = Code_Variable_Find_Slot_From_Local_Name(name);
        if (found >= 0) {
            uint32_t resultWord = static_cast<uint32_t>(found) + 99328u;
            resultWord += 672u;
            return static_cast<int32_t>(resultWord);
        }
        /* @0xd3224 is an original tail B, not a call followed by local work. */
        return Variable_BuiltIn_Find(name);
    }

    if (selector == -5) {
        /* @0xd309c..0xd30c0: duplicate first, then read +0x04 and +0x0c. */
        const uint32_t copiedName = object_wire::address(YYStrDup(name));
        const uint32_t globalNamesTable = object_wire::address(g_VarNamesGlobal);
        const uint32_t globalWord04 = object_wire::read(globalNamesTable, 0x04u);
        const uint32_t globalNameArray = object_wire::read(globalNamesTable, 0x0cu);
        uint32_t newWord04 = globalWord04;
        if (!arm_signed_less(indexWord, globalWord04)) {
            newWord04 = indexWord + 1u; // @0xd30b0..0xd30b4, signed GE
        }
        object_wire::write(globalNameArray, indexWord << 2, copiedName);
        object_wire::write(globalNamesTable, 0x04u, newWord04);
        uint32_t resultWord = indexWord + 99328u;
        resultWord += 672u;
        return static_cast<int32_t>(resultWord);
    }

    if (selector != -1) {
        uint32_t resultWord = indexWord + 99328u;
        resultWord += 672u;
        return static_cast<int32_t>(resultWord);
    }

    /* @0xd2f58..0xd2f68: raw +0x00 gate on g_VarNamesInstance. */
    const uint32_t instanceNamesTable = object_wire::address(g_VarNamesInstance);
    const uint32_t instanceWord00 = object_wire::read(instanceNamesTable, 0x00u);
    if (arm_signed_less(indexWord, instanceWord00)) {
        /* @0xd31e8..0xd3200: a below-bound index duplicates into the
         * instance-name array; count is raised only for signed index>=count. */
        const uint32_t instanceCopy = object_wire::address(YYStrDup(name));
        const uint32_t instanceWord04 = object_wire::read(instanceNamesTable, 0x04u);
        const uint32_t instanceNameArray = object_wire::read(instanceNamesTable, 0x0cu);
        uint32_t newWord04 = instanceWord04;
        if (!arm_signed_less(indexWord, instanceWord04)) {
            newWord04 = indexWord + 1u;
        }
        object_wire::write(instanceNameArray, indexWord << 2, instanceCopy);
        object_wire::write(instanceNamesTable, 0x04u, newWord04);
    }

    /* @0xd2f6c..0xd2f94: this second duplicate is the hash key, distinct
     * from the optional g_VarNamesInstance copy above. */
    const uint32_t hashName = object_wire::address(YYStrDup(name));
    const uint32_t mapCell = object_wire::address(g_instanceVarLookup);
    const uint32_t mapAddress = object_wire::read(mapCell, 0u);
    const uint32_t mapWord04BeforeGate = object_wire::read(mapAddress, 0x04u);
    uint32_t rawMapWord04ForInsert = mapWord04BeforeGate;
    const uint32_t mapWord0cBeforeGate = object_wire::read(mapAddress, 0x0cu);

    if (arm_signed_less(mapWord0cBeforeGate, mapWord04BeforeGate)) {
        /* @0xd30d8..0xd3120: grow the raw +0x00/+0x08/+0x10 map state,
         * allocate 12-byte entries at source line 70, publish, then memset. */
        const uint32_t oldWord00 = object_wire::read(mapAddress, 0x00u);
        const uint32_t oldTableAddress = object_wire::read(mapAddress, 0x10u);
        const uint32_t newWord00 = oldWord00 << 1;
        const uint32_t newWord08 = newWord00 - 1u;
        const uint32_t allocationWords = newWord00 + (oldWord00 << 2);
        const uint32_t allocationBytes = allocationWords << 2;
        object_wire::write(mapAddress, 0x00u, newWord00);
        object_wire::write(mapAddress, 0x08u, newWord08);
        void *newTable = MemoryManager::Alloc(
            allocationBytes, kCodeVariableFindSetSource, 70, true);
        const uint32_t newTableAddress = object_wire::address(newTable);
        object_wire::write(mapAddress, 0x10u, newTableAddress);
        memset(newTable, 0, allocationBytes);

        /* @0xd3128..0xd314c: retain the original VFP s32->f32, multiply
         * by the literal word 0x3f19999a, and f32->s32 conversion. */
        const uint32_t scaleBits = 0x3f19999au;
        const uint32_t capacityForThreshold = object_wire::read(mapAddress, 0x00u);
        object_wire::write(mapAddress, 0x04u, 0u);
        const bool newCapacityNonpositive = !arm_signed_less(0u, capacityForThreshold);
        uint32_t thresholdWord = 0u;
        __asm__ volatile(
            "vmov s15, %2\n\t"
            "vmov s13, %1\n\t"
            "vcvt.f32.s32 s14, s13\n\t"
            "vmul.f32 s15, s14, s15\n\t"
            "vcvt.s32.f32 s15, s15\n\t"
            "vmov %0, s15"
            : "=&r"(thresholdWord)
            : "r"(capacityForThreshold), "r"(scaleBits)
            : "s13", "s14", "s15", "memory");
        object_wire::write(mapAddress, 0x0cu, thresholdWord);

        if (!newCapacityNonpositive) {
            /* @0xd3154..0xd3170: live +0x10 reload, then clear only each
             * record's raw +0x08 word; the back-edge is a do/while walk. */
            const uint32_t clearWords = newWord00 + (newWord00 << 1);
            const uint32_t clearTableAddress = object_wire::read(mapAddress, 0x10u);
            const uint32_t clearEnd = clearTableAddress + (clearWords << 2);
            uint32_t clearCursor = clearTableAddress;
            do {
                object_wire::write(clearCursor, 0x08u, 0u);
                clearCursor += 12u;
            } while (clearCursor != clearEnd);
        }

        if (arm_signed_less(0u, oldWord00)) {
            /* @0xd3174..0xd31ac: scan oldWord00 entries; only signed-positive
             * stored hashes are reinserted into the newly published table. */
            uint32_t oldCursor = oldTableAddress;
            uint32_t rehashIndex = 0u;
            for (;;) {
                const uint32_t storedHash = object_wire::read(oldCursor, 0x08u);
                rehashIndex += 1u;
                if (arm_signed_less(0u, storedHash)) {
                    const uint32_t storedKey = object_wire::read(oldCursor, 0u);
                    const uint32_t storedValue = object_wire::read(oldCursor, 0x04u);
                    reinterpret_cast<CHashMap<const char *, int, 7> *>(
                        static_cast<uintptr_t>(mapAddress))->Insert(
                            reinterpret_cast<const char *>(static_cast<uintptr_t>(storedKey)),
                            static_cast<int32_t>(storedValue));
                }
                const bool finished = rehashIndex == oldWord00;
                oldCursor += 12u;
                if (finished) {
                    break;
                }
            }
        }

        /* @0xd31b0: Free is unconditional, including a null old table. */
        MemoryManager::Free(reinterpret_cast<const void *>(
            static_cast<uintptr_t>(oldTableAddress)));

        /* @0xd31bc..0xd31e0: reload map+0, convert it, then read map+4
         * between VCVT and VMUL as the original does, and refresh +0x0c. */
        uint32_t refreshedThreshold = 0u;
        uint32_t refreshedWord00 = 0u;
        __asm__ volatile(
            "vmov s15, %4\n\t"
            "ldr %2, [%3]\n\t"
            "vmov s13, %2\n\t"
            "vcvt.f32.s32 s14, s13\n\t"
            "ldr %1, [%3, #4]\n\t"
            "vmul.f32 s15, s14, s15\n\t"
            "vcvt.s32.f32 s15, s15\n\t"
            "vmov %0, s15"
            : "=&r"(refreshedThreshold), "=&r"(rawMapWord04ForInsert), "=&r"(refreshedWord00)
            : "r"(mapAddress), "r"(scaleBits)
            : "s13", "s14", "s15", "memory");
        (void)refreshedWord00;
        object_wire::write(mapAddress, 0x0cu, refreshedThreshold);
    }

    /* @0xd2f9c..0xd2fac: use the +0x04 word captured before the gate, or the
     * growth path's live d31d4 reload; increment and publish before hashing. */
    rawMapWord04ForInsert += 1u;
    object_wire::write(mapAddress, 0x04u, rawMapWord04ForInsert);
    const char *const storedName = reinterpret_cast<const char *>(
        static_cast<uintptr_t>(hashName));
    uint32_t hash = CHashMapCalculateHash<const char *>(storedName);
    hash &= 0x7fffffffu;
    const uint32_t mask = object_wire::read(mapAddress, 0x08u);
    const uint32_t tableAddress = object_wire::read(mapAddress, 0x10u);
    uint32_t slot = hash & mask;
    uint32_t entryAddress = tableAddress + (((slot << 1) + slot) << 2);
    uint32_t recordHash = object_wire::read(entryAddress, 0x08u);

    if (recordHash == 0u) {
        /* @0xd30c4..0xd30d0: empty initial bucket writes key/value/hash. */
        object_wire::write(entryAddress, 0x00u, hashName);
        object_wire::write(entryAddress, 0x04u, indexWord);
        object_wire::write(entryAddress, 0x08u, hash);
        uint32_t resultWord = indexWord + 99328u;
        resultWord += 672u;
        return static_cast<int32_t>(resultWord);
    }

    /* @0xd2fd8..0xd2fe8: capture the raw +0x00 word and begin probing. */
    const uint32_t bucketBase = object_wire::read(mapAddress, 0x00u);
    uint32_t probeDistance = 0u;
    uint32_t currentName = hashName;
    uint32_t currentValue = indexWord;
    uint32_t currentHash = hash;
    for (;;) {
        const uint32_t maskedRecordHash = recordHash & mask;
        uint32_t distance = (bucketBase + slot - maskedRecordHash) & mask;
        if (arm_signed_less(distance, probeDistance)) {
            /* @0xd2fec..0xd3008: Robin-Hood swap in raw write order:
             * old key/value are read first, then hash, key, and value stores. */
            const uint32_t displacedName = object_wire::read(entryAddress, 0x00u);
            const uint32_t displacedValue = object_wire::read(entryAddress, 0x04u);
            object_wire::write(entryAddress, 0x08u, currentHash);
            currentHash = recordHash;
            object_wire::write(entryAddress, 0x00u, currentName);
            currentName = displacedName;
            object_wire::write(entryAddress, 0x04u, currentValue);
            currentValue = displacedValue;
            probeDistance = distance + 1u;
        } else {
            if (distance == probeDistance && recordHash == currentHash &&
                object_wire::read(entryAddress, 0x00u) == currentName) {
                /* @0xd3060..0xd3078: re-read +0x04, update key/value/hash,
                 * then decrement the earlier optimistic count increment. */
                uint32_t currentCount = object_wire::read(mapAddress, 0x04u);
                object_wire::write(entryAddress, 0x00u, currentName);
                object_wire::write(entryAddress, 0x04u, currentValue);
                currentCount -= 1u;
                object_wire::write(entryAddress, 0x08u, recordHash);
                object_wire::write(mapAddress, 0x04u, currentCount);
                uint32_t resultWord = indexWord + 99328u;
                resultWord += 672u;
                return static_cast<int32_t>(resultWord);
            }
            if (distance != probeDistance) {
                distance = probeDistance; // @0xd3044 conditional MOVNE
            }
            probeDistance = distance + 1u;
        }

        /* @0xd300c..0xd3028: advance the bucket, reload its +0x08 word,
         * and stop at the first zero hash without a separate count check. */
        slot = (slot + 1u) & mask;
        entryAddress = tableAddress + (((slot << 1) + slot) << 2);
        recordHash = object_wire::read(entryAddress, 0x08u);
        if (recordHash == 0u) {
            object_wire::write(entryAddress, 0x00u, currentName);
            object_wire::write(entryAddress, 0x04u, currentValue);
            object_wire::write(entryAddress, 0x08u, currentHash);
            uint32_t resultWord = indexWord + 99328u;
            resultWord += 672u;
            return static_cast<int32_t>(resultWord);
        }
    }
}

/* The original directly calls the global unsized allocation operator at
 * 0xd1e78 (_Znwj); this declaration preserves that named external edge without
 * adding a container constructor or a local allocation stub.
 */
void *operator new(size_t);

void Code_Variable_Init(int globalNameCount, int instanceNameCount, int32_t) {
    const uint32_t globalCountWord = static_cast<uint32_t>(globalNameCount);
    const uint32_t instanceCountWord = static_cast<uint32_t>(instanceNameCount);
    const uint32_t globalNames = object_wire::address(g_VarNamesGlobal);
    const uint32_t instanceNames = object_wire::address(g_VarNamesInstance);

    /* @0xd1d80..0xd1d98: save the incoming global count and resolve the
     * g_VarNamesGlobal GOT slot 0x3edba4 (pool 0xd1f5c, RELATIVE addend
     * 0x47a19c). The unnamed third integer argument in r2 is not read.
     */
    const uint32_t oldGlobalCount = object_wire::read(globalNames, 0x00u);
    if (oldGlobalCount != 0u) {
        /* @0xd1da4..0xd1dc4: read +0x0c once and call Free even when that
         * pointer word is zero. Preserve the original +0x0c, +0x04, +0x00
         * clear order on both branches.
         */
        const uint32_t oldGlobalArray = object_wire::read(globalNames, 0x0cu);
        if (oldGlobalArray == 0u) {
            MemoryManager::Free(nullptr); // @0xd1db0 branch copy at 0xd1f28
            object_wire::write(globalNames, 0x0cu, oldGlobalArray);
            object_wire::write(globalNames, 0x04u, oldGlobalArray);
            object_wire::write(globalNames, 0x00u, 0u);
        } else {
            MemoryManager::Free(reinterpret_cast<const void *>(
                static_cast<uintptr_t>(oldGlobalArray))); // @0xd1db0
            object_wire::write(globalNames, 0x0cu, 0u);
            object_wire::write(globalNames, 0x04u, 0u);
            object_wire::write(globalNames, 0x00u, 0u);
        }
    }

    /* @0xd1dc8..0xd1dfc: only a nonzero input count enters allocation. Keep
     * the shift's 32-bit wrap and re-read +0x0c after the preceding cleanup.
     * The zero-byte case still calls Free with the live pointer word.
     */
    if (globalCountWord != 0u) {
        const uint32_t globalBytes = globalCountWord << 2;
        const uint32_t oldGlobalArray = object_wire::read(globalNames, 0x0cu);
        if (globalBytes == 0u) {
            MemoryManager::Free(reinterpret_cast<const void *>(
                static_cast<uintptr_t>(oldGlobalArray))); // @0xd1f48
            object_wire::write(globalNames, 0x0cu, globalBytes);
            object_wire::write(globalNames, 0x04u, globalBytes);
        } else {
            /* @0xd1ddc..0xd1df4: pool 0xd1f60 plus add @0xd1dec
             * resolves the cARRAY_CLASS.h source path at 0x3326e8. The call
             * is ReAlloc(pointer, count*4, path, 0x11b, false).
             */
            void *const resizedGlobalArray = MemoryManager::ReAlloc(
                reinterpret_cast<void *>(static_cast<uintptr_t>(oldGlobalArray)),
                globalBytes, kCodeVariableFindAllocSource, 0x11b, false);
            object_wire::write(globalNames, 0x0cu,
                               object_wire::address(resizedGlobalArray)); // @0xd1df8
        }
        object_wire::write(globalNames, 0x00u, globalCountWord); // @0xd1dfc
    }

    /* @0xd1e00..0xd1e34: the second independent 16-byte object is reached
     * through GOT slot 0x3edba8 (pool 0xd1f64, addend 0x47a18c). Its cleanup
     * uses the same explicit Free(NULL) and +0x0c/+0x04/+0x00 store order.
     */
    const uint32_t oldInstanceCount = object_wire::read(instanceNames, 0x00u);
    if (oldInstanceCount != 0u) {
        const uint32_t oldInstanceArray = object_wire::read(instanceNames, 0x0cu);
        if (oldInstanceArray == 0u) {
            MemoryManager::Free(nullptr); // @0xd1e20 branch copy at 0xd1f18
            object_wire::write(instanceNames, 0x0cu, oldInstanceArray);
            object_wire::write(instanceNames, 0x04u, oldInstanceArray);
            object_wire::write(instanceNames, 0x00u, 0u);
        } else {
            MemoryManager::Free(reinterpret_cast<const void *>(
                static_cast<uintptr_t>(oldInstanceArray))); // @0xd1e20
            object_wire::write(instanceNames, 0x0cu, 0u);
            object_wire::write(instanceNames, 0x04u, 0u);
            object_wire::write(instanceNames, 0x00u, 0u);
        }
    }

    /* @0xd1e38..0xd1e68: r1's count is scaled independently. This path
     * re-reads g_VarNamesInstance+0x0c, uses the same source VA 0x3326e8
     * through the second pool word at 0xd1f68, and retains line 0x11b.
     */
    if (instanceCountWord != 0u) {
        const uint32_t instanceBytes = instanceCountWord << 2;
        const uint32_t oldInstanceArray = object_wire::read(instanceNames, 0x0cu);
        if (instanceBytes == 0u) {
            MemoryManager::Free(reinterpret_cast<const void *>(
                static_cast<uintptr_t>(oldInstanceArray))); // @0xd1f38
            object_wire::write(instanceNames, 0x0cu, instanceBytes);
            object_wire::write(instanceNames, 0x04u, instanceBytes);
        } else {
            void *const resizedInstanceArray = MemoryManager::ReAlloc(
                reinterpret_cast<void *>(static_cast<uintptr_t>(oldInstanceArray)),
                instanceBytes, kCodeVariableFindAllocSource, 0x11b, false);
            object_wire::write(instanceNames, 0x0cu,
                               object_wire::address(resizedInstanceArray)); // @0xd1e68
        }
        object_wire::write(instanceNames, 0x00u, instanceCountWord); // @0xd1e6c
    }

    /* @0xd1e70..0xd1eb8: allocate a raw 20-byte map object (no constructor
     * edge), set its observed +0x00/+0x08/+0x10 words, allocate 1536 table
     * bytes with MemoryManager.h:70, publish +0x10, then memset the table.
     */
    void *const mapStorage = ::operator new(20u); // @0xd1e78 -> _Znwj
    const uint32_t mapAddress = object_wire::address(mapStorage);
    object_wire::write(mapAddress, 0x00u, 128u); // @0xd1e90
    object_wire::write(mapAddress, 0x08u, 127u); // @0xd1e94
    object_wire::write(mapAddress, 0x10u, 0u);   // @0xd1ea4
    void *const allocatedTable = MemoryManager::Alloc(
        1536u, kCodeVariableFindSetSource, 70, true); // @0xd1ea8
    object_wire::write(mapAddress, 0x10u,
                       object_wire::address(allocatedTable)); // @0xd1eb4
    memset(allocatedTable, 0, 1536u); // @0xd1eb8, imported libc edge

    /* @0xd1ebc..0xd1ee0: read +0x00, load the exact 0x3f19999a scale,
     * clear +0x04, and keep CMP's signed-positive decision equivalent while
     * reproducing the VFP conversions and operation order. The asm writes
     * only the observed raw +0x04 word; +0x0c is published afterwards.
     */
    const uint32_t thresholdCapacity = object_wire::read(mapAddress, 0x00u);
    constexpr uint32_t scaleBits = 0x3f19999au;
    constexpr uint32_t zeroWord = 0u;
    uint32_t thresholdWord = 0u;
    __asm__ volatile(
        "vmov s15, %[scale]\n\t"
        "str %[zero], [%[map], #4]\n\t"
        "cmp %[capacity], %[zero]\n\t"
        "vmov s13, %[capacity]\n\t"
        "vcvt.f32.s32 s14, s13\n\t"
        "vmul.f32 s15, s14, s15\n\t"
        "vcvt.s32.f32 s15, s15\n\t"
        "vmov %[threshold], s15"
        : [threshold] "=&r"(thresholdWord)
        : [map] "r"(mapAddress), [capacity] "r"(thresholdCapacity),
          [scale] "r"(scaleBits), [zero] "r"(zeroWord)
        : "cc", "memory", "s13", "s14", "s15");
    object_wire::write(mapAddress, 0x0cu, thresholdWord); // @0xd1edc

    if (arm_signed_less(0u, thresholdCapacity)) {
        /* @0xd1ee4..0xd1f00: rebuild the end from capacity*3 words, live-read
         * +0x10 after memset, clear only each 12-byte entry's raw +0x08 word,
         * and retain the original do/while pointer equality test.
         */
        const uint32_t recordWords = thresholdCapacity + (thresholdCapacity << 1);
        const uint32_t tableAddress = object_wire::read(mapAddress, 0x10u);
        const uint32_t clearEnd = tableAddress + (recordWords << 2);
        uint32_t clearCursor = tableAddress;
        do {
            object_wire::write(clearCursor, 0x08u, 0u);
            clearCursor += 12u;
        } while (clearCursor != clearEnd);
    }

    /* @0xd1f04..0xd1f14: resolve the third GOT binding, then publish the new
     * map address to the named 4-byte g_instanceVarLookup cell only after its
     * table and threshold fields have been written.
     */
    const uint32_t lookupCell = object_wire::address(g_instanceVarLookup);
    object_wire::write(lookupCell, 0x00u, mapAddress);
}

