# Cally's Caves 2 — reconstruction

The main line of this repository is the **C reconstruction** of the shipped game: the
original GameMaker Studio 1.4 runner (`libyoyo.so`, ARMv7) is recovered function by
function into C, and the shipped GML bytecode is lowered into readable C. Every recovered
piece is anchored to the original bytes and checked by differential execution against the
pinned original (`sha256 3bbedd09…0fbe3a`), not by "it builds".

The earlier Rust engine is kept as a separate sub-project in [`rust/`](rust/README.md).

## Layout

| path | what |
| --- | --- |
| `reconstruction/reverse-v1/` | runner reverse engineering: instruction census, cards, claims ledger, recovered C/C++ (`c/`, `cpp/`), oracle harnesses. Current status and next break point: [`STATUS.md`](reconstruction/reverse-v1/STATUS.md) |
| `c-recon/` | GML bytecode → C lowering (all 1354 CODE bodies) plus the C host, collision, objects, rooms and draw; see [`c-recon/README.md`](c-recon/README.md) |
| `diff/` | C ↔ reference differential harness |
| `reconstruction/contracts/`, `reconstruction/db/`, `reconstruction/live-mem/` | evidence contracts, card database, live-memory oracle data |
| `scripts/` | generators, audits and differential drivers (C side and Rust side) |
| `assets/` | data extracted from the original APK, shared by both sides |
| `rust/` | independent Rust/Cargo workspace (`rust/crates/`, Android shell `rust/android-build/`) |
| `AGENTS.md` | working method and evidence rules — read first |

## Method in one paragraph

Fix the bytes first (body ranges, instruction streams, constants, sha-pinned), then write an
implementation whose every statement points back to an instruction offset, then compare
against the original under an oracle (Unicorn ARM emulation of the pinned `libyoyo.so`,
real-linked chains, O0/O2/O2-no-inline builds) with negative controls that must be
detected. Coverage figures use a fixed denominator; see `AGENTS.md` §1–§2.

## Rust sub-project

```sh
cargo test --manifest-path rust/Cargo.toml --workspace --all-targets
bash scripts/build_apk.sh      # -> rust/android-build/CallysCaves2_64bit_Rust.apk
```
