# Document 4 — Internal Data Contracts

All shared objects are defined here. Implementation uses **Pydantic v2** models in `athena/contracts/` (immutable via `model_config = ConfigDict(frozen=True)` unless noted).

## Versioning Strategy

Every top-level contract includes:

```python
schema_version: str = "1.0.0"
```

- **Minor** bump: additive fields with defaults; deserializers accept older versions.
- **Major** bump: breaking field removal/rename; migration required.
- Serialization: JSON (MCP, history, cache keys) and JSONL (audit log).
- Unknown fields: ignored on read (`extra="ignore"`).

---

## ConsultationRequest

Inbound from MCP `consult` tool.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| `schema_version` | `str` | no | `"1.0.0"` | semver pattern |
| `consultation_id` | `UUID` | no | generated | set by engine if absent |
| `advisor_type` | `str` | yes | — | must exist in profile registry |
| `question` | `str` | yes | — | 1–32_000 chars |
| `session_context` | `SessionContext` | no | `{}` | see below |
| `mode` | `ConsultationMode` | no | `"standard"` | enum |
| `constraints` | `ConsultConstraints` | no | `{}` | overrides mode defaults |
| `metadata` | `dict[str, str]` | no | `{}` | client id, trace id |

**Immutability:** frozen after engine acceptance.

**Evolution:** `metadata` carries forward-compatible client hints.

---

## SessionContext

Ephemeral context from Composer.

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| `goal` | `str \| None` | no | `null` | max 8_000 |
| `current_plan` | `str \| None` | no | `null` | max 16_000 |
| `relevant_files` | `list[str]` | no | `[]` | repo-relative paths, max 50 |
| `recent_errors` | `list[str]` | no | `[]` | max 20 items, 2_000 chars each |
| `attempts` | `list[str]` | no | `[]` | max 20 items |
| `open_files` | `list[str]` | no | `[]` | optional Phase 2+ |

---

## ConsultConstraints

Optional per-request overrides.

| Field | Type | Default | Validation |
|-------|------|---------|------------|
| `max_cost_usd` | `float \| None` | from mode | > 0 |
| `max_latency_ms` | `int \| None` | from mode | > 0 |
| `provider_allowlist` | `list[str] \| None` | `null` | known provider ids |
| `provider_denylist` | `list[str]` | `[]` | — |
| `require_local` | `bool` | `false` | — |
| `privacy_redact` | `bool` | `false` | strip paths/secrets in logs |

---

## ConsultationMode

```python
ConsultationMode = Literal[
    "standard", "consensus", "local_first",
    "budget", "premium", "fast", "security"
]
```

---

## AdvisorProfile

Declarative; loaded from YAML. See [advisor-profiles.md](./advisor-profiles.md).

| Field | Type | Required |
|-------|------|----------|
| `id` | `str` | yes |
| `display_name` | `str` | yes |
| `description` | `str` | yes |
| `capability_profiles` | `list[str]` | yes |
| `capability_weights` | `dict[str, float]` | no |
| `default_mode` | `ConsultationMode` | no |
| `prompt_template` | `str` | yes |
| `output_schema` | `str` | no |
| `extends` | `str \| None` | no |
| `version` | `str` | yes |

---

## CapabilityProfile

| Field | Type | Required |
|-------|------|----------|
| `id` | `str` | yes |
| `capabilities` | `list[str]` | yes |
| `min_scores` | `dict[str, float]` | no |
| `description` | `str` | no |

---

## CapabilityVector

Output of Capability Resolver.

| Field | Type | Description |
|-------|------|-------------|
| `required` | `dict[str, float]` | capability id → weight (0–1) |
| `optional` | `dict[str, float]` | nice-to-have |
| `advisor_type` | `str` | source profile id |
| `resolved_profiles` | `list[str]` | expanded capability profile ids |

---

## ExecutionPlan

Output of Strategy Engine. See [strategy-engine.md](./strategy-engine.md).

| Field | Type | Default |
|-------|------|---------|
| `mode` | `ConsultationMode` | — |
| `num_advisors` | `int` | `1` |
| `max_cost_usd` | `float` | — |
| `max_latency_ms` | `int` | — |
| `provider_allowlist` | `list[str] \| None` | — |
| `fallback_chain` | `list[str]` | `[]` |
| `retry_policy` | `RetryPolicy` | — |
| `use_cache` | `bool` | `true` |
| `cache_ttl_seconds` | `int` | mode-dependent |
| `skip_memory_enrichment` | `bool` | `false` |
| `parallel_execution` | `bool` | `false` |

---

## RetryPolicy

| Field | Type | Default |
|-------|------|---------|
| `max_attempts` | `int` | `3` |
| `backoff_ms` | `list[int]` | `[500, 2000, 8000]` |
| `retry_on` | `list[str]` | `["rate_limit", "timeout", "server_error"]` |
| `fail_fast_on` | `list[str]` | `["auth_error", "invalid_request"]` |

---

## RoutingDecision

Output of Model Router.

| Field | Type | Description |
|-------|------|-------------|
| `selected_models` | `list[ModelRef]` | ordered; parallel if consensus |
| `estimated_cost_usd` | `float` | sum for parallel |
| `estimated_latency_ms` | `int` | max for parallel |
| `rationale` | `str` | human-readable |
| `fallback_models` | `list[ModelRef]` | if primary fails |

---

## ModelRef

| Field | Type | Description |
|-------|------|-------------|
| `provider_id` | `str` | e.g. `anthropic` |
| `model_id` | `str` | registry key, not API string |
| `api_model` | `str` | provider-specific name |
| `capabilities` | `list[str]` | advertised |

---

## ConsultationContext

Built by Context Builder; sent to provider.

| Field | Type | Description |
|-------|------|-------------|
| `system_prompt` | `str` | composed prompt |
| `user_message` | `str` | formatted packet |
| `token_estimate` | `int` | pre-flight |
| `sections` | `list[ContextSection]` | for debugging |
| `memory_snapshot_id` | `str \| None` | link to memory state |
| `git_commit` | `str \| None` | HEAD at build time |

---

## ContextSection

| Field | Type |
|-------|------|
| `name` | `str` |
| `priority` | `int` |
| `content` | `str` |
| `token_count` | `int` |
| `truncated` | `bool` |

---

## ProviderRequest

| Field | Type |
|-------|------|
| `request_id` | `UUID` |
| `model` | `ModelRef` |
| `messages` | `list[Message]` |
| `max_tokens` | `int` |
| `temperature` | `float` |
| `stream` | `bool` |
| `timeout_ms` | `int` |
| `metadata` | `dict[str, str]` |

---

## ProviderResponse

| Field | Type |
|-------|------|
| `request_id` | `UUID` |
| `content` | `str` |
| `finish_reason` | `str` |
| `usage` | `TokenUsage` |
| `cost_usd` | `float` |
| `latency_ms` | `int` |
| `raw` | `dict \| None` | redacted; debug only |

---

## TokenUsage

| Field | Type |
|-------|------|
| `input_tokens` | `int` |
| `output_tokens` | `int` |
| `total_tokens` | `int` |

---

## ConsultationResult

Returned to MCP / Composer.

| Field | Type | Description |
|-------|------|-------------|
| `schema_version` | `str` | `"1.0.0"` |
| `consultation_id` | `UUID` | — |
| `advisor_type` | `str` | — |
| `summary` | `str` | required |
| `reasoning` | `str` | — |
| `recommendations` | `list[str]` | — |
| `risks` | `list[str]` | — |
| `confidence` | `float` | 0–1 |
| `next_steps` | `list[str]` | — |
| `suggested_advisor_type` | `str \| None` | soft correction |
| `memory_freshness` | `MemoryFreshness` | — |
| `execution` | `ExecutionMetadata` | cost, model, latency |
| `warnings` | `list[str]` | thin context, stale memory |
| `cached` | `bool` | — |

---

## MemoryFreshness

| Field | Type |
|-------|------|
| `last_indexed_commit` | `str \| None` |
| `current_commit` | `str \| None` |
| `commits_behind` | `int` |
| `index_age_seconds` | `int` |
| `files_stale_count` | `int` |

---

## ExecutionMetadata

| Field | Type |
|-------|------|
| `mode` | `ConsultationMode` |
| `models_used` | `list[ModelRef]` |
| `total_cost_usd` | `float` |
| `total_latency_ms` | `int` |
| `cache_hit` | `bool` |

---

## ProjectMemorySnapshot

Read-only view for context builder.

| Field | Type |
|-------|------|
| `snapshot_id` | `str` |
| `architecture_summary` | `str \| None` |
| `modules` | `list[ModuleSummary]` |
| `conventions` | `list[str]` |
| `recent_decisions` | `list[DesignDecision]` |
| `relevant_subgraph` | `GraphSlice \| None` |
| `embedding_hits` | `list[EmbeddingHit]` |

---

## DesignDecision

| Field | Type |
|-------|------|
| `id` | `UUID` |
| `decision` | `str` |
| `rationale` | `str \| None` |
| `affects` | `list[str]` |
| `created_at` | `datetime` |
| `source` | `Literal["remember", "consultation", "import"]` |

---

## HistoryEntry

Persisted consultation record.

| Field | Type |
|-------|------|
| `id` | `UUID` |
| `timestamp` | `datetime` |
| `advisor_type` | `str` |
| `question` | `str` |
| `session_context_hash` | `str` |
| `result` | `ConsultationResult` |
| `followed` | `bool \| None` |
| `outcome` | `str \| None` |
| `git_commit` | `str \| None` |

---

## IndexStatus

| Field | Type |
|-------|------|
| `state` | `Literal["idle", "running", "error", "ready"]` |
| `last_full_index_at` | `datetime \| None` |
| `last_incremental_at` | `datetime \| None` |
| `files_indexed` | `int` |
| `modules_indexed` | `int` |
| `error_message` | `str \| None` |

---

## CacheKey

Computed deterministically:

```
sha256(advisor_type + question_normalized + session_context_hash + git_commit + mode)
```

Stored with TTL per mode in `core/cache.py`.

---

## Exception Payload (serializable)

All Athena exceptions expose `.to_dict()` for MCP error responses:

| Field | Type |
|-------|------|
| `code` | `str` |
| `message` | `str` |
| `details` | `dict` |
| `retryable` | `bool` |
