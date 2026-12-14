-- Native libyoyo.so reverse-engineering evidence database.
-- Derived: rebuild with `python3 scripts/build_native_evidence_db.py`.
-- Source of truth remains the module registries (functions.json), recovered
-- C/C++ sources, and differential receipt JSON files under
-- reconstruction/reverse-v1/{c,cpp}/.

PRAGMA foreign_keys = ON;

CREATE TABLE module (
    path            TEXT PRIMARY KEY,       -- relative to repo root
    kind            TEXT NOT NULL CHECK (kind IN ('c', 'cpp')),
    has_registry    INTEGER NOT NULL,       -- 1 if functions.json exists
    registry_schema TEXT,
    source_count    INTEGER NOT NULL,       -- *.c / *.cpp files inside module
    function_count  INTEGER NOT NULL,       -- rows in functions.json
    receipt_count   INTEGER NOT NULL,       -- *receipt*.json files inside module
    diff_count      INTEGER NOT NULL        -- *_diff.py files inside module
);

CREATE TABLE source_file (
    path                TEXT PRIMARY KEY,
    module_path         TEXT NOT NULL REFERENCES module(path),
    sha256              TEXT NOT NULL,
    size_bytes          INTEGER NOT NULL,
    is_test_or_driver   INTEGER NOT NULL,   -- 1 for *_test / *_driver / check helpers
    in_registry         INTEGER NOT NULL DEFAULT 0,
    in_receipt          INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE native_function (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    module_path          TEXT NOT NULL REFERENCES module(path),
    entry_va             TEXT,
    symbol               TEXT,
    size_bytes           INTEGER,
    body_sha256          TEXT,
    translation_source   TEXT,
    recorded_source_sha  TEXT,
    actual_source_sha    TEXT,
    sha_status           TEXT NOT NULL CHECK (sha_status IN ('ok', 'drift', 'missing', 'unrecorded')),
    translation          TEXT,
    semantics            TEXT,
    tier                 TEXT,
    original_executed    INTEGER,           -- 1/0/NULL
    phase_complete       INTEGER,           -- 1/0/NULL
    equivalence_axis_4   TEXT,
    raw_json             TEXT NOT NULL
);

CREATE TABLE receipt (
    path                TEXT PRIMARY KEY,
    module_path         TEXT NOT NULL REFERENCES module(path),
    schema              TEXT,               -- NULL for earlier free-form receipts
    original_entry      TEXT,
    original_sha256     TEXT,
    pass_flag           INTEGER,            -- 1/0/NULL if free-form
    configs_count       INTEGER NOT NULL DEFAULT 0,
    neg_total           INTEGER NOT NULL DEFAULT 0,
    neg_detected        INTEGER NOT NULL DEFAULT 0,
    source_count        INTEGER NOT NULL DEFAULT 0,
    sha_ok              INTEGER NOT NULL DEFAULT 0,
    sha_drift           INTEGER NOT NULL DEFAULT 0,
    sha_missing         INTEGER NOT NULL DEFAULT 0,
    equivalence_axis_4  TEXT,
    raw_json            TEXT NOT NULL
);

CREATE TABLE receipt_source (
    receipt_path        TEXT NOT NULL REFERENCES receipt(path),
    source_path         TEXT NOT NULL,      -- relative to repo root if resolved
    recorded_sha256     TEXT,
    actual_sha256       TEXT,
    sha_status          TEXT NOT NULL CHECK (sha_status IN ('ok', 'drift', 'missing', 'unrecorded')),
    PRIMARY KEY (receipt_path, source_path)
);

CREATE TABLE diff_script (
    path                TEXT PRIMARY KEY,
    module_path         TEXT NOT NULL REFERENCES module(path),
    sha256              TEXT NOT NULL
);

CREATE TABLE diff_run (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    script_path         TEXT NOT NULL,
    script_sha256       TEXT NOT NULL,
    git_head            TEXT,
    ran_at              TEXT NOT NULL,      -- ISO-8601 UTC
    exit_code           INTEGER NOT NULL,
    duration_sec        REAL NOT NULL,
    summary_line        TEXT
);

CREATE INDEX idx_fn_module ON native_function(module_path);
CREATE INDEX idx_fn_entry ON native_function(entry_va);
CREATE INDEX idx_fn_sha_status ON native_function(sha_status);
CREATE INDEX idx_receipt_module ON receipt(module_path);
CREATE INDEX idx_src_module ON source_file(module_path);

CREATE VIEW v_module_summary AS
SELECT
    m.path,
    m.kind,
    m.has_registry,
    m.registry_schema,
    m.source_count,
    m.function_count,
    m.receipt_count,
    m.diff_count,
    (SELECT COUNT(*) FROM native_function f
      WHERE f.module_path = m.path AND f.sha_status IN ('drift', 'missing')) AS fn_sha_issues,
    (SELECT COUNT(*) FROM receipt r
      WHERE r.module_path = m.path AND (r.sha_drift > 0 OR r.sha_missing > 0)) AS receipt_sha_issues,
    (SELECT COUNT(*) FROM source_file s
      WHERE s.module_path = m.path AND s.is_test_or_driver = 0
        AND s.in_registry = 0 AND s.in_receipt = 0) AS unindexed_sources
FROM module m
ORDER BY unindexed_sources DESC, m.path;

CREATE VIEW v_sha_drift AS
SELECT 'function' AS kind, module_path, COALESCE(symbol, entry_va, '?') AS target,
       translation_source AS source_path, sha_status,
       recorded_source_sha AS recorded, actual_source_sha AS actual
FROM native_function
WHERE sha_status IN ('drift', 'missing')
UNION ALL
SELECT 'receipt' AS kind, r.module_path, rs.receipt_path AS target,
       rs.source_path, rs.sha_status,
       rs.recorded_sha256 AS recorded, rs.actual_sha256 AS actual
FROM receipt_source rs
JOIN receipt r ON r.path = rs.receipt_path
WHERE rs.sha_status IN ('drift', 'missing');

CREATE VIEW v_unindexed_sources AS
SELECT s.module_path, s.path, s.size_bytes, s.sha256
FROM source_file s
WHERE s.is_test_or_driver = 0
  AND s.in_registry = 0
  AND s.in_receipt = 0
ORDER BY s.module_path, s.path;
