#!/usr/bin/env python3
"""Run indexed *_diff.py harnesses and record results in native_evidence.db.

Usage:
    python3 scripts/run_native_diffs.py --filter texture_npot
    python3 scripts/run_native_diffs.py --all
"""
from __future__ import annotations

import argparse
import hashlib
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "reconstruction" / "db" / "native_evidence.db"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def git_head() -> str | None:
    try:
        res = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             cwd=ROOT, capture_output=True, text=True, check=True)
        return res.stdout.strip()
    except Exception:
        return None


SCRIPT_ARGS = {
    "reconstruction/reverse-v1/c/spine_level_a/tools/level_a_diff.py": ["--run"],
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--filter", default="", help="only run scripts whose path contains this substring")
    ap.add_argument("--all", action="store_true", help="run every indexed *_diff.py")
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()

    if not args.all and not args.filter:
        ap.error("specify --filter <substr> or --all")
    if not args.db.is_file():
        raise SystemExit(f"DB not found: {args.db} (run scripts/build_native_evidence_db.py first)")

    con = sqlite3.connect(args.db)
    con.execute("""
        CREATE TABLE IF NOT EXISTS diff_run (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            script_path   TEXT NOT NULL,
            script_sha256 TEXT NOT NULL,
            git_head      TEXT,
            ran_at        TEXT NOT NULL,
            exit_code     INTEGER NOT NULL,
            duration_sec  REAL NOT NULL,
            summary_line  TEXT
        )
    """)

    rows = [r[0] for r in con.execute("SELECT path FROM diff_script ORDER BY path")]
    if args.filter:
        rows = [p for p in rows if args.filter in p]
    if not rows:
        print("No matching diff scripts.")
        return 0

    head = git_head()
    failures = 0
    for rel_path in rows:
        full = ROOT / rel_path
        t0 = time.monotonic()
        ran_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        extra_args = SCRIPT_ARGS.get(rel_path, [])
        try:
            proc = subprocess.run(
                [sys.executable, str(full), *extra_args],
                cwd=full.parent,
                capture_output=True,
                text=True,
                timeout=args.timeout,
            )
            rc = proc.returncode
            lines = [ln.strip() for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()]
            summary = lines[-1][:500] if lines else ""
        except subprocess.TimeoutExpired:
            rc = 124
            summary = f"TIMEOUT after {args.timeout}s"
        dt = time.monotonic() - t0
        con.execute(
            """INSERT INTO diff_run
               (script_path, script_sha256, git_head, ran_at, exit_code, duration_sec, summary_line)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (rel_path, sha256_file(full), head, ran_at, rc, round(dt, 2), summary),
        )
        con.commit()
        status = "PASS" if rc == 0 else f"FAIL({rc})"
        print(f"[{status}] {rel_path} ({dt:.1f}s) {summary[:140]}")
        if rc != 0:
            failures += 1

    con.close()
    print(f"\nRan {len(rows)} script(s): {len(rows) - failures} passed, {failures} failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
