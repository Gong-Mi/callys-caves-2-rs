#!/usr/bin/env python3
"""Build reconstruction/db/native_evidence.db from reverse-v1/{c,cpp}/.

Indexes every module directory, functions.json entry, *receipt*.json artifact,
*_diff.py harness, and .c/.cpp source file under reconstruction/reverse-v1/{c,cpp}/,
and verifies every recorded source_sha256 against the file currently on disk.

Usage:
    python3 scripts/build_native_evidence_db.py
    python3 scripts/build_native_evidence_db.py --check
    python3 scripts/build_native_evidence_db.py --out reconstruction/db/native_evidence.db
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
REV_ROOT = ROOT / "reconstruction" / "reverse-v1"
SCHEMA_PATH = ROOT / "reconstruction" / "db" / "native_evidence.sql"
DEFAULT_DB = ROOT / "reconstruction" / "db" / "native_evidence.db"

TEST_OR_DRIVER_RE = re.compile(r"(_test|_driver|_check|_harness|test_|driver_)", re.IGNORECASE)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def as_int_bool(val: Any) -> int | None:
    if isinstance(val, bool):
        return 1 if val else 0
    return None


def classify_sha(recorded: str | None, actual: str | None) -> str:
    if not recorded:
        return "unrecorded"
    if actual is None:
        return "missing"
    if recorded.lower() == actual.lower():
        return "ok"
    return "drift"


def extract_symbol(entry: dict[str, Any]) -> str | None:
    if isinstance(entry.get("symbol"), str):
        return entry["symbol"]
    syms = entry.get("symbols")
    if isinstance(syms, list) and syms:
        first = syms[0]
        if isinstance(first, str):
            return first
        if isinstance(first, dict) and isinstance(first.get("name"), str):
            return first["name"]
    if isinstance(entry.get("name"), str):
        return entry["name"]
    return None


def extract_source(entry: dict[str, Any]) -> str | None:
    for key in ("translation_source", "source", "c_source", "cpp_source", "file"):
        val = entry.get(key)
        if isinstance(val, str) and val:
            return val
    return None


def extract_source_sha(entry: dict[str, Any]) -> str | None:
    for key in ("translation_source_sha256", "source_sha256", "c_source_sha256"):
        val = entry.get(key)
        if isinstance(val, str) and val:
            return val
    return None


def discover_modules() -> list[tuple[str, Path]]:
    modules: list[tuple[str, Path]] = []
    for kind in ("c", "cpp"):
        base = REV_ROOT / kind
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if child.is_dir() and child.name != "__pycache__":
                modules.append((kind, child))
    return modules


def build_db(out_path: Path) -> dict[str, Any]:
    tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")
    if tmp_path.exists():
        tmp_path.unlink()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(tmp_path)
    con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    stats = {
        "modules": 0,
        "modules_with_registry": 0,
        "sources": 0,
        "functions": 0,
        "fn_sha_ok": 0,
        "fn_sha_drift": 0,
        "fn_sha_missing": 0,
        "fn_sha_unrecorded": 0,
        "receipts": 0,
        "receipts_structured": 0,
        "receipts_pass": 0,
        "receipts_fail": 0,
        "receipt_sha_drift": 0,
        "receipt_sha_missing": 0,
        "diff_scripts": 0,
        "unindexed_sources": 0,
    }

    for kind, mod_dir in discover_modules():
        mod_rel = rel(mod_dir)
        reg_path = mod_dir / "functions.json"
        has_reg = 1 if reg_path.is_file() else 0
        reg_data: Any = None
        reg_schema: str | None = None
        if has_reg:
            try:
                reg_data = json.loads(reg_path.read_text(encoding="utf-8"))
                if isinstance(reg_data, dict) and isinstance(reg_data.get("schema"), str):
                    reg_schema = reg_data["schema"]
            except Exception:
                reg_data = None

        src_paths = sorted(
            p for p in mod_dir.rglob("*")
            if p.is_file() and p.suffix in (".c", ".cpp") and "__pycache__" not in p.parts
        )
        receipt_paths = sorted(
            p for p in mod_dir.rglob("*receipt*.json")
            if p.is_file() and "__pycache__" not in p.parts
        )
        diff_paths = sorted(
            p for p in mod_dir.rglob("*_diff.py")
            if p.is_file() and "__pycache__" not in p.parts
        )

        # Normalize functions list
        fns: list[dict[str, Any]] = []
        if isinstance(reg_data, dict) and isinstance(reg_data.get("functions"), list):
            fns = [x for x in reg_data["functions"] if isinstance(x, dict)]
        elif isinstance(reg_data, list):
            fns = [x for x in reg_data if isinstance(x, dict)]

        con.execute(
            """INSERT INTO module
               (path, kind, has_registry, registry_schema, source_count,
                function_count, receipt_count, diff_count)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (mod_rel, kind, has_reg, reg_schema, len(src_paths),
             len(fns), len(receipt_paths), len(diff_paths)),
        )
        stats["modules"] += 1
        stats["modules_with_registry"] += has_reg

        # Index source files
        src_sha_map: dict[str, str] = {}
        for sp in src_paths:
            sr = rel(sp)
            digest = sha256_file(sp)
            src_sha_map[sr] = digest
            is_test = 1 if TEST_OR_DRIVER_RE.search(sp.stem) else 0
            con.execute(
                """INSERT INTO source_file
                   (path, module_path, sha256, size_bytes, is_test_or_driver)
                   VALUES (?, ?, ?, ?, ?)""",
                (sr, mod_rel, digest, sp.stat().st_size, is_test),
            )
            stats["sources"] += 1

        # Index diff scripts
        for dp in diff_paths:
            con.execute(
                "INSERT INTO diff_script (path, module_path, sha256) VALUES (?, ?, ?)",
                (rel(dp), mod_rel, sha256_file(dp)),
            )
            stats["diff_scripts"] += 1

        # Index functions.json entries
        for entry in fns:
            src_name = extract_source(entry)
            recorded_sha = extract_source_sha(entry)
            actual_sha: str | None = None
            resolved_src: str | None = src_name
            if src_name:
                cand = mod_dir / src_name
                if not cand.is_file():
                    cand = ROOT / src_name
                if cand.is_file():
                    resolved_src = rel(cand)
                    actual_sha = src_sha_map.get(resolved_src) or sha256_file(cand)
                    con.execute(
                        "UPDATE source_file SET in_registry = 1 WHERE path = ?",
                        (resolved_src,),
                    )
            status = classify_sha(recorded_sha, actual_sha)
            stats[f"fn_sha_{status}"] += 1
            stats["functions"] += 1

            con.execute(
                """INSERT INTO native_function
                   (module_path, entry_va, symbol, size_bytes, body_sha256,
                    translation_source, recorded_source_sha, actual_source_sha,
                    sha_status, translation, semantics, tier,
                    original_executed, phase_complete, equivalence_axis_4, raw_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    mod_rel,
                    str(entry["entry"]) if entry.get("entry") is not None else None,
                    extract_symbol(entry),
                    entry.get("size") if isinstance(entry.get("size"), int) else None,
                    entry.get("body_sha256") if isinstance(entry.get("body_sha256"), str) else None,
                    resolved_src,
                    recorded_sha,
                    actual_sha,
                    status,
                    entry.get("translation") if isinstance(entry.get("translation"), str) else None,
                    entry.get("semantics") if isinstance(entry.get("semantics"), str) else None,
                    entry.get("tier") if isinstance(entry.get("tier"), str) else None,
                    as_int_bool(entry.get("original_executed")),
                    as_int_bool(entry.get("phase_complete")),
                    entry.get("equivalence_axis_4") if isinstance(entry.get("equivalence_axis_4"), str) else None,
                    json.dumps(entry, ensure_ascii=False, sort_keys=True),
                ),
            )

        # Index receipts
        for rp in receipt_paths:
            rr = rel(rp)
            raw_text = rp.read_text(encoding="utf-8")
            try:
                rd = json.loads(raw_text)
            except Exception:
                continue
            if not isinstance(rd, dict):
                continue

            schema = rd.get("schema") if isinstance(rd.get("schema"), str) else None
            if schema:
                stats["receipts_structured"] += 1
            orig = rd.get("original") if isinstance(rd.get("original"), dict) else {}
            orig_entry = orig.get("entry") if isinstance(orig.get("entry"), str) else None
            orig_sha = orig.get("sha256") if isinstance(orig.get("sha256"), str) else None
            pass_flag = as_int_bool(rd.get("PASS"))
            if pass_flag == 1:
                stats["receipts_pass"] += 1
            elif pass_flag == 0:
                stats["receipts_fail"] += 1

            configs = rd.get("configs") if isinstance(rd.get("configs"), list) else []
            neg_total = 0
            neg_detected = 0
            for cfg in configs:
                if not isinstance(cfg, dict):
                    continue
                ncs = cfg.get("negative_controls")
                if isinstance(ncs, list):
                    for nc in ncs:
                        if isinstance(nc, dict) and "detected" in nc:
                            neg_total += 1
                            if nc["detected"]:
                                neg_detected += 1

            # Collect source -> sha256 pairs from both structured and free-form receipts
            src_pairs: dict[str, str | None] = {}
            cand = rd.get("candidate") if isinstance(rd.get("candidate"), dict) else {}
            if isinstance(cand.get("source_sha256"), dict):
                for sname, ssha in cand["source_sha256"].items():
                    if isinstance(sname, str):
                        src_pairs[sname] = ssha if isinstance(ssha, str) else None
            elif isinstance(cand.get("source"), str) and isinstance(cand.get("source_sha256"), str):
                src_pairs[cand["source"]] = cand["source_sha256"]
            elif isinstance(cand.get("sources"), list):
                for sname in cand["sources"]:
                    if isinstance(sname, str):
                        src_pairs.setdefault(sname, None)
            if isinstance(rd.get("sources"), dict):
                for sname, ssha in rd["sources"].items():
                    if isinstance(sname, str) and isinstance(ssha, str):
                        src_pairs.setdefault(sname, ssha)
            elif isinstance(rd.get("sources"), list):
                for sname in rd["sources"]:
                    if isinstance(sname, str):
                        src_pairs.setdefault(sname, None)
            if isinstance(rd.get("source"), str):
                src_pairs.setdefault(rd["source"], None)

            con.execute(
                """INSERT INTO receipt
                   (path, module_path, schema, original_entry, original_sha256,
                    pass_flag, configs_count, neg_total, neg_detected,
                    source_count, equivalence_axis_4, raw_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    rr, mod_rel, schema, orig_entry, orig_sha,
                    pass_flag, len(configs), neg_total, neg_detected,
                    len(src_pairs),
                    rd.get("equivalence_axis_4") if isinstance(rd.get("equivalence_axis_4"), str) else None,
                    json.dumps(rd, ensure_ascii=False, sort_keys=True),
                ),
            )
            stats["receipts"] += 1

            sha_ok = sha_drift = sha_missing = 0
            for sname, ssha in src_pairs.items():
                cand_p = rp.parent / sname
                if not cand_p.is_file():
                    cand_p = mod_dir / sname
                if not cand_p.is_file():
                    cand_p = ROOT / sname
                actual_sha = None
                resolved = sname
                if cand_p.is_file():
                    resolved = rel(cand_p)
                    actual_sha = src_sha_map.get(resolved) or sha256_file(cand_p)
                    con.execute(
                        "UPDATE source_file SET in_receipt = 1 WHERE path = ?",
                        (resolved,),
                    )
                status = classify_sha(ssha, actual_sha)
                if status == "ok":
                    sha_ok += 1
                elif status == "drift":
                    sha_drift += 1
                    stats["receipt_sha_drift"] += 1
                elif status == "missing":
                    sha_missing += 1
                    stats["receipt_sha_missing"] += 1
                con.execute(
                    """INSERT OR REPLACE INTO receipt_source
                       (receipt_path, source_path, recorded_sha256, actual_sha256, sha_status)
                       VALUES (?, ?, ?, ?, ?)""",
                    (rr, resolved, ssha, actual_sha, status),
                )
            con.execute(
                "UPDATE receipt SET sha_ok = ?, sha_drift = ?, sha_missing = ? WHERE path = ?",
                (sha_ok, sha_drift, sha_missing, rr),
            )

    stats["unindexed_sources"] = con.execute(
        "SELECT COUNT(*) FROM v_unindexed_sources"
    ).fetchone()[0]

    con.commit()
    con.close()
    os.replace(tmp_path, out_path)
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_DB)
    ap.add_argument("--check", action="store_true",
                    help="exit non-zero if any recorded source_sha256 drifts or is missing")
    args = ap.parse_args()

    stats = build_db(args.out)
    print(f"DB: {args.out}")
    print(f"  modules:   {stats['modules']} ({stats['modules_with_registry']} with functions.json)")
    print(f"  sources:   {stats['sources']} (.c/.cpp), {stats['unindexed_sources']} unindexed")
    print(f"  functions: {stats['functions']} "
          f"(sha ok={stats['fn_sha_ok']}, drift={stats['fn_sha_drift']}, "
          f"missing={stats['fn_sha_missing']}, unrecorded={stats['fn_sha_unrecorded']})")
    print(f"  receipts:  {stats['receipts']} "
          f"(structured={stats['receipts_structured']}, PASS={stats['receipts_pass']}, "
          f"FAIL={stats['receipts_fail']}, sha_drift={stats['receipt_sha_drift']}, "
          f"sha_missing={stats['receipt_sha_missing']})")
    print(f"  diff scripts (*_diff.py): {stats['diff_scripts']}")

    issues = (stats["fn_sha_drift"] + stats["fn_sha_missing"]
              + stats["receipt_sha_drift"] + stats["receipt_sha_missing"]
              + stats["receipts_fail"])
    if args.check and issues > 0:
        con = sqlite3.connect(args.out)
        print("\nSHA / RECEIPT ISSUES:", file=sys.stderr)
        for row in con.execute("SELECT kind, module_path, target, source_path, sha_status FROM v_sha_drift LIMIT 30"):
            print(" ", row, file=sys.stderr)
        con.close()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
