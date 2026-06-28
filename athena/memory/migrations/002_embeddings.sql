INSERT OR IGNORE INTO schema_migrations (version, applied_at)
VALUES (2, datetime('now'));

CREATE TABLE IF NOT EXISTS embeddings (
    chunk_id TEXT PRIMARY KEY,
    file_path TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    snippet TEXT NOT NULL,
    embedding BLOB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_embeddings_file ON embeddings(file_path);

CREATE INDEX IF NOT EXISTS idx_embeddings_hash ON embeddings(content_hash);
