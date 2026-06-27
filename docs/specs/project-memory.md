# Document 9 — Project Memory Specification

Project Memory is Athena's durable understanding of a repository. It survives across consultations and Cursor sessions.

---

## What Is Remembered

| Category | Source | Phase |
|----------|--------|-------|
| Module graph (imports) | Indexer AST/regex | 3 |
| File metadata (path, hash, language, module) | Indexer | 3 |
| Top-level symbols | Indexer | 5 |
| Architecture summary | Generated from graph + config | 3 |
| Design decisions | `athena_remember`, consultations | 3 |
| Consultation summaries | ConsultationMemory | 3 |
| Conventions | `.athena/conventions.yaml`, detected patterns | 3 |
| File chunk embeddings | Indexer + sqlite-vec | 5 |
| Project lore (summarized old consultations) | Background summarizer | 5 |

---

## What Is Forgotten / Expired

| Data | Policy |
|------|--------|
| File metadata | Removed when file deleted (git diff) |
| Embeddings | Invalidated on file hash change |
| Consultation cache | TTL per mode |
| Raw consultation history | Pruned after `retention_days` (default 90); summary kept in lore |
| Failed index attempts | Logs only; not persisted >7 days |
| Stale graph edges | Removed on incremental index |

---

## Storage Layout

```text
.athena/
├── memory.db              # SQLite primary store
├── config.yaml            # User overrides (index scope, retention)
├── conventions.yaml       # Optional committed conventions
├── profiles.yaml          # Project advisor overrides
├── prompts/               # Project prompt overrides
└── .gitignore             # Default: ignore memory.db
```

**Environment override:** `ATHENA_DATA_DIR` → alternate data path.

---

## SQLite Schema

### `schema_migrations`

| Column | Type |
|--------|------|
| version | INTEGER PK |
| applied_at | TEXT |

### `index_state`

| Column | Type |
|--------|------|
| id | INTEGER PK (1 row) |
| last_full_index_at | TEXT |
| last_incremental_at | TEXT |
| last_indexed_commit | TEXT |
| files_indexed | INTEGER |
| modules_indexed | INTEGER |

### `files`

| Column | Type |
|--------|------|
| path | TEXT PK |
| content_hash | TEXT |
| language | TEXT |
| module_id | TEXT |
| size_bytes | INTEGER |
| updated_at | TEXT |

### `modules`

| Column | Type |
|--------|------|
| id | TEXT PK |
| name | TEXT |
| path | TEXT |
| summary | TEXT |

### `graph_edges`

| Column | Type |
|--------|------|
| src | TEXT |
| dst | TEXT |
| edge_type | TEXT |
| PRIMARY KEY (src, dst, edge_type) |

Edge types: `IMPORTS`, `BELONGS_TO`, `AFFECTS`, `APPLIES_TO`.

### `symbols` (Phase 5)

| Column | Type |
|--------|------|
| id | TEXT PK |
| name | TEXT |
| kind | TEXT |
| file_path | TEXT |
| line | INTEGER |

### `design_decisions`

| Column | Type |
|--------|------|
| id | TEXT PK |
| decision | TEXT |
| rationale | TEXT |
| affects_json | TEXT |
| tags_json | TEXT |
| source | TEXT |
| created_at | TEXT |

### `consultation_history`

| Column | Type |
|--------|------|
| id | TEXT PK |
| timestamp | TEXT |
| advisor_type | TEXT |
| question | TEXT |
| result_json | TEXT |
| git_commit | TEXT |
| cost_usd | REAL |

### `consultation_cache`

| Column | Type |
|--------|------|
| cache_key | TEXT PK |
| result_json | TEXT |
| expires_at | TEXT |

### `embeddings` (Phase 5, sqlite-vec)

| Column | Type |
|--------|------|
| chunk_id | TEXT PK |
| file_path | TEXT |
| chunk_index | INTEGER |
| embedding | BLOB |
| content_hash | TEXT |

---

## Embeddings

- Model: configurable (`config.yaml` → `embedding_model`, default small local or API).
- Chunk size: 512 tokens, 64 overlap.
- Indexed on: source files in index scope only.
- Query: top-k cosine similarity for `question` in context builder.

Phase 3: embeddings optional/disabled if sqlite-vec unavailable.

---

## Knowledge Graph

In-process via `RepositoryGraph` over `graph_edges` + `modules` + `symbols`.

Operations:

- `neighbors(module, depth)` — BFS on IMPORTS
- `modules_for_files(paths)` — map file → module → related
- `decisions_affecting(module)` — via AFFECTS edges

No Neo4j. SQL suffices through Phase 5.

---

## Design Decisions

Stored via `athena_remember` or tagged automatically from consultations (opt-in `auto_extract_decisions: false` default).

Retrieved in `ProjectMemorySnapshot.recent_decisions` (limit 5, ranked by relevance to `relevant_files`).

---

## Project Conventions

Sources (merged):

1. `.athena/conventions.yaml` (explicit)
2. `AGENTS.md` / `.cursor/rules` excerpts (Phase 5, optional parse)
3. Detected: formatter configs (`.prettierrc`, `ruff.toml`) as metadata only

---

## Architecture Summaries

Generated text block stored in `index_state` or `modules.summary`:

- Top-level directory purposes (from README + heuristics)
- Primary frameworks detected (`package.json`, `pyproject.toml`)
- Entry points (`main`, `index`, `app`)

Regenerated on full index.

---

## Memory Freshness

See `MemoryFreshness` in [data-contracts.md](./data-contracts.md).

Computed in `ProjectMemory.ensure_fresh()`:

```python
commits_behind = git rev-list --count last_indexed_commit..HEAD
if commits_behind > max_commits_behind:
    await indexer.incremental_index()
```

Default `max_commits_behind=5` before auto-incremental during consult.

---

## Indexing

**Module:** `athena/memory/indexer.py`

### Index Scope

`.athena/config.yaml`:

```yaml
index:
  include: ["src/**", "lib/**", "packages/**"]
  exclude: ["**/node_modules/**", "**/dist/**", "**/.git/**"]
  max_file_bytes: 524288
```

### Full Index

1. Walk scoped files
2. Detect language
3. Assign module (directory heuristic + package roots)
4. Parse imports (tree-sitter or regex fallback per language)
5. Update graph edges
6. Update `index_state`

### Incremental Index

1. `git diff --name-status last_indexed_commit..HEAD`
2. Process added/modified/deleted only
3. Update commit pointer

### Language Support (phased)

| Phase | Languages |
|-------|-----------|
| 3 | Python, TypeScript/JavaScript |
| 5 | Go, Rust, Java |

---

## Synchronization

| Strategy | When |
|----------|------|
| Auto incremental | `consult()` if stale |
| Manual | `athena_index` tool |
| Git hook (optional) | post-commit → `athena index` CLI |

No file watcher in Phase 3.

---

## Pruning

| Job | Schedule |
|-----|----------|
| Expired cache rows | every consult startup |
| History older than retention | weekly |
| Orphan graph nodes | after incremental index |

---

## Migration Strategy

- Alembic-style numbered SQL in `memory/migrations/`
- `MemoryStore.migrate()` on startup
- Backup: copy `memory.db` to `memory.db.bak` before major migration

---

## Recovery

| Failure | Recovery |
|---------|----------|
| Corrupt SQLite | Delete `memory.db`; full reindex |
| Partial index | `athena_index mode=full` |
| Missing git | Index filesystem only; no commit tracking; warn |

---

## Interface

See `ProjectMemory`, `Indexer`, `MemoryStore` in [interfaces.md](./interfaces.md).

---

## Pitfalls

- Indexing `node_modules` — strict exclude defaults required.
- Binary files — skip by extension list.
- Large monorepos — scope to workspace subpath via config.
- Cloud Agents: workspace is git checkout; same layout applies.

---

## Extension Points

- New language: implement `LanguageIndexer` protocol in `memory/indexers/{lang}.py`
- New edge type: add to graph schema + indexer
- Team sync: HTTP Athena service with shared memory.db (Phase 5)
