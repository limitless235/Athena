# Document 5 — MCP Tool Specification

MCP server name: **`athena`**. Tool invocation prefix: `Athena:tool_name`.

Spec version: **1.0.0**. Backward compatibility: additive JSON fields only in minor releases.

---

## Authentication Assumptions

| Secret | Source | Used by |
|--------|--------|---------|
| `ANTHROPIC_API_KEY` | `.cursor/mcp.json` env / `${env:...}` | anthropic provider |
| `OPENAI_API_KEY` | env | openai provider |
| `GOOGLE_API_KEY` | env | google provider |
| `OLLAMA_HOST` | env, default `http://localhost:11434` | ollama provider |

Athena MCP tools are **read-only** with respect to the workspace (no file writes except `.athena/`). Provider keys never returned in responses or logs (redacted).

No MCP-level auth between Cursor and Athena (local stdio trust boundary). HTTP transport (Phase 4): Bearer token via `ATHENA_MCP_TOKEN`.

---

## Tool: `consult`

### Purpose

Primary consultation entry point. Runs full Consultation Engine pipeline.

### Input Schema

```json
{
  "type": "object",
  "required": ["advisor_type", "question"],
  "properties": {
    "advisor_type": {
      "type": "string",
      "description": "Advisor profile ID. Fetch valid values from athena://profiles"
    },
    "question": { "type": "string", "minLength": 1, "maxLength": 32000 },
    "session_context": {
      "type": "object",
      "properties": {
        "goal": { "type": "string" },
        "current_plan": { "type": "string" },
        "relevant_files": { "type": "array", "items": { "type": "string" } },
        "recent_errors": { "type": "array", "items": { "type": "string" } },
        "attempts": { "type": "array", "items": { "type": "string" } }
      },
      "additionalProperties": false
    },
    "mode": {
      "type": "string",
      "enum": ["standard", "consensus", "local_first", "budget", "premium", "fast", "security"],
      "default": "standard"
    },
    "constraints": {
      "type": "object",
      "properties": {
        "max_cost_usd": { "type": "number", "exclusiveMinimum": 0 },
        "max_latency_ms": { "type": "integer", "exclusiveMinimum": 0 },
        "provider_allowlist": { "type": "array", "items": { "type": "string" } },
        "require_local": { "type": "boolean" }
      }
    }
  },
  "additionalProperties": false
}
```

### Output Schema

JSON text content block matching `ConsultationResult` ([data-contracts.md](./data-contracts.md)).

### Streaming

| Phase | Support |
|-------|---------|
| Phase 1 | **No** — single JSON response |
| Phase 2+ | Optional `consult_stream` internal; MCP may expose progress notifications via logging only |
| Phase 4 | Structured streaming if Cursor MCP Apps extension adopted |

### Error Handling

| Error | HTTP-like code | MCP behavior |
|-------|----------------|--------------|
| Unknown `advisor_type` | 400 | Tool error; lists valid profiles |
| Budget exceeded | 402 | Tool error; suggests `mode: budget` or higher limit |
| No eligible model | 503 | Tool error; retryable |
| Provider auth failure | 401 | Tool error; not retryable |
| Timeout | 504 | Tool error; retryable |
| Index failure (non-fatal) | — | Success with `warnings` |

Error body: `{ "code", "message", "details", "retryable" }`.

### Versioning

- Input: unknown fields ignored.
- Output: always includes `schema_version`.
- `advisor_type` validated at runtime against registry, not JSON Schema enum.

### Failure Modes

- Provider timeout → retry per `RetryPolicy`; then partial result with warning.
- All providers fail → error returned; consultation logged as failed in history.
- Stale memory → consult proceeds with `warnings`; `memory_freshness` populated.
- Thin `session_context` → consult proceeds with `warnings` listing missing fields.

### Expected Latency

| Mode | P50 | P95 |
|------|-----|-----|
| fast | 3s | 15s |
| standard | 8s | 45s |
| premium | 15s | 90s |
| consensus | 20s | 120s |

Excludes cold MCP startup (~1–3s stdio).

### Backward Compatibility

Adding optional input fields and output fields is non-breaking. Renaming `advisor_type` values requires profile migration guide.

---

## Tool: `athena_status`

### Purpose

Return project memory health, index state, provider availability, config version.

### Input Schema

```json
{ "type": "object", "properties": {}, "additionalProperties": false }
```

### Output Schema

```json
{
  "schema_version": "1.0.0",
  "workspace_root": "/path/to/project",
  "git": {
    "current_commit": "abc123",
    "branch": "main"
  },
  "memory": {
    "state": "ready",
    "last_indexed_commit": "abc123",
    "commits_behind": 0,
    "index_age_seconds": 120,
    "files_indexed": 842,
    "modules_indexed": 56
  },
  "providers": [
    { "id": "anthropic", "available": true, "last_check_ms": 12 }
  ],
  "profiles_loaded": 7,
  "models_registered": 12
}
```

### Streaming

No.

### Expected Latency

< 500ms (no provider calls unless `check_providers: true` optional flag Phase 2+).

---

## Tool: `athena_index`

### Purpose

Trigger full or incremental project memory indexing.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "mode": {
      "type": "string",
      "enum": ["incremental", "full"],
      "default": "incremental"
    },
    "paths": {
      "type": "array",
      "items": { "type": "string" },
      "description": "Optional subset; empty = whole project per config scope"
    }
  }
}
```

### Output Schema

```json
{
  "schema_version": "1.0.0",
  "status": "completed",
  "mode": "incremental",
  "files_processed": 14,
  "modules_updated": 3,
  "duration_ms": 2100,
  "commit": "abc123"
}
```

### Error Handling

- Not a git repo → error with `code: not_a_git_repository`
- Index already running → error `code: index_in_progress` (retryable)

### Expected Latency

Incremental: 1–30s. Full: 30s–5min depending on repo size.

---

## Tool: `athena_remember`

### Purpose

Persist explicit design decision to project memory.

### Input Schema

```json
{
  "type": "object",
  "required": ["decision"],
  "properties": {
    "decision": { "type": "string", "minLength": 1 },
    "rationale": { "type": "string" },
    "affects": { "type": "array", "items": { "type": "string" } },
    "tags": { "type": "array", "items": { "type": "string" } }
  }
}
```

### Output Schema

```json
{
  "schema_version": "1.0.0",
  "id": "uuid",
  "stored_at": "2026-06-27T12:00:00Z",
  "decision": "..."
}
```

### Expected Latency

< 200ms.

---

## Tool: `get_consultation_history`

### Purpose

Retrieve past consultations for transparency and follow-up.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "advisor_type": { "type": "string" },
    "limit": { "type": "integer", "default": 10, "maximum": 100 },
    "since": { "type": "string", "format": "date-time" },
    "consultation_id": { "type": "string", "format": "uuid" }
  }
}
```

If `consultation_id` set, returns single entry; others ignored.

### Output Schema

```json
{
  "schema_version": "1.0.0",
  "entries": [ "HistoryEntry..." ],
  "total": 42
}
```

Sensitive: may contain code snippets from questions. Respect `privacy_redact` config.

---

## MCP Prompts

Registered in `mcp_server/prompts.py`. Each prompt pre-fills `consult` arguments.

| Prompt name | advisor_type | Default question template |
|-------------|--------------|----------------------------|
| `architecture-review` | architecture | Review the proposed architecture for: {{focus}} |
| `security-audit` | security | Audit security implications of: {{focus}} |
| `debugging-assist` | debugging | Diagnose root cause of: {{error}} |
| `planning-review` | planning | Evaluate implementation plan for: {{goal}} |
| `code-review` | review | Review code changes for: {{focus}} |
| `optimization-review` | optimization | Identify optimization opportunities for: {{focus}} |
| `documentation-review` | documentation | Improve documentation for: {{focus}} |

Prompt arguments: `{ "focus": string }` etc. Prompt returns messages instructing Composer to call `consult` with filled params.

---

## MCP Resources

### `athena://profiles`

**MIME:** `application/json`

Returns list of `AdvisorProfile` summaries (id, display_name, description, default_mode). No prompt template bodies (keep resource small).

### `athena://models`

**MIME:** `application/json`

Returns model registry entries (provider, capabilities, cost tier). Phase 2+.

### `athena://status`

**MIME:** `application/json`

Read-only mirror of `athena_status` output. For `fetch_mcp_resource` without tool call.

### Future Resources

| URI | Phase | Purpose |
|-----|-------|---------|
| `athena://history/{id}` | 3 | Single consultation |
| `athena://decisions` | 3 | Design decisions list |
| `athena://conventions` | 5 | Project conventions |

---

## MCP Server Lifecycle

See [plugin-contract.md](./plugin-contract.md).

---

## Host Compatibility Matrix

| Host | consult | status | index | remember | history | Prompts | Resources |
|------|---------|--------|-------|----------|---------|---------|-----------|
| Cursor Agent | yes | yes | yes | yes | yes | yes | yes |
| Cursor Cloud Agent | yes | yes | partial | yes | yes | yes | team MCP |
| Cursor CLI `-p` | partial | yes | yes | yes | yes | unknown | partial |
| Future CLI/VS Code | yes | yes | yes | yes | yes | if supported | yes |

---

## Pitfalls

- Do not embed provider API keys in tool responses.
- Do not return full file contents in history by default (summarize).
- Large `consult` responses may exceed MCP message limits — cap `recommendations` at 20 items; truncate with notice.
