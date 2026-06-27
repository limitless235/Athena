CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

INSERT OR IGNORE INTO schema_migrations (version, applied_at)
VALUES (1, datetime('now'));

CREATE TABLE IF NOT EXISTS index_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_full_index_at TEXT,
    last_incremental_at TEXT,
    last_indexed_commit TEXT,
    files_indexed INTEGER NOT NULL DEFAULT 0,
    modules_indexed INTEGER NOT NULL DEFAULT 0,
    architecture_summary TEXT
);

INSERT OR IGNORE INTO index_state (id) VALUES (1);

CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY,
    content_hash TEXT,
    language TEXT,
    module_id TEXT,
    size_bytes INTEGER,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS modules (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    path TEXT NOT NULL,
    summary TEXT
);

CREATE TABLE IF NOT EXISTS graph_edges (
    src TEXT NOT NULL,
    dst TEXT NOT NULL,
    edge_type TEXT NOT NULL,
    PRIMARY KEY (src, dst, edge_type)
);

CREATE TABLE IF NOT EXISTS symbols (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    file_path TEXT NOT NULL,
    line INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS design_decisions (
    id TEXT PRIMARY KEY,
    decision TEXT NOT NULL,
    rationale TEXT,
    affects_json TEXT NOT NULL DEFAULT '[]',
    tags_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL DEFAULT 'remember',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS consultation_history (
    id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    advisor_type TEXT NOT NULL,
    question TEXT NOT NULL,
    session_context_hash TEXT NOT NULL,
    result_json TEXT NOT NULL,
    followed INTEGER,
    outcome TEXT,
    git_commit TEXT
);

CREATE TABLE IF NOT EXISTS consultation_cache (
    cache_key TEXT PRIMARY KEY,
    result_json TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS project_lore (
    id TEXT PRIMARY KEY,
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL
);
