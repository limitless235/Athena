# Document 6 — Consultation Lifecycle

End-to-end flow for a single `consult()` invocation.

```mermaid
sequenceDiagram
  participant C as Composer
  participant MCP as MCP Server
  participant CE as ConsultationEngine
  participant PM as ProjectMemory
  participant CB as ContextBuilder
  participant CR as CapabilityResolver
  participant SE as StrategyEngine
  participant MR as ModelRouter
  participant P as Provider
  participant RP as ResponseParser
  participant H as HistoryStore
  participant Cache as Cache

  C->>MCP: consult(advisor_type, question, session_context, mode)
  MCP->>CE: ConsultationRequest
  CE->>CR: resolve(advisor_type, question)
  CR-->>CE: CapabilityVector
  CE->>PM: ensure_fresh()
  PM-->>CE: MemoryFreshness
  CE->>SE: plan(capability_vector, request, freshness)
  SE->>Cache: get(key)?
  alt cache hit
    Cache-->>SE: ConsultationResult
    SE-->>CE: cached result
  else cache miss
    SE-->>CE: ExecutionPlan
    CE->>PM: snapshot(relevant_files, question)
    PM-->>CE: ProjectMemorySnapshot
    CE->>CB: build(request, profile)
    CB-->>CE: ConsultationContext
    CE->>MR: route(capability_vector, plan)
    MR-->>CE: RoutingDecision
    CE->>P: complete(ProviderRequest)
    P-->>CE: ProviderResponse
    CE->>RP: parse(raw)
    RP-->>CE: ParsedAdvice
    CE->>H: append(HistoryEntry)
    CE->>Cache: set(key, result)
  end
  CE-->>MCP: ConsultationResult
  MCP-->>C: JSON structured advice
```

---

## Stage Responsibilities

| Stage | Input | Output | Side effects |
|-------|-------|--------|--------------|
| MCP ingress | JSON args | `ConsultationRequest` | Log trace id |
| Capability Resolver | advisor_type, question | `CapabilityVector` | None |
| Project Memory sync | workspace state | `MemoryFreshness` | May run incremental index |
| Strategy Engine | vector, request, freshness | `ExecutionPlan` or cached result | Cache read |
| Context Builder | request, profile, snapshot | `ConsultationContext` | File reads (read-only) |
| Model Router | vector, plan | `RoutingDecision` | Optional health checks |
| Provider | context | `ProviderResponse` | External API call; cost |
| Response Parser | raw text | `ParsedAdvice` | None |
| History | full record | — | SQLite append |
| Cache | result | — | SQLite/内存 write |

---

## Data Transformations

### 1. MCP → ConsultationRequest

- Generate `consultation_id` if absent.
- Normalize paths in `relevant_files` to repo-relative POSIX paths.
- Apply default `mode` from advisor profile if not specified.

### 2. Capability Resolution

- Load `AdvisorProfile` from registry.
- Expand composed capability profiles (see [advisor-profiles.md](./advisor-profiles.md)).
- Merge weights; produce `CapabilityVector`.

### 3. Strategy Planning

- Load mode template from `config/modes.yaml`.
- Merge request `constraints` over mode defaults.
- Compute cache key: `CacheKey` ([data-contracts.md](./data-contracts.md)).
- If cache hit and `use_cache`: short-circuit to return.

### 4. Memory Snapshot

- If `skip_memory_enrichment` (fast mode): minimal snapshot (conventions only).
- Else: graph neighbors for `relevant_files`, embedding search for `question`, recent decisions.

### 5. Context Build

Priority allocation via `TokenBudgetManager`:

| Priority | Section | Max share |
|----------|---------|-----------|
| 1 | question + goal | 15% |
| 2 | recent_errors + attempts | 20% |
| 3 | relevant file contents | 35% |
| 4 | memory snapshot (architecture, decisions) | 25% |
| 5 | prior consultations summary | 5% |

### 6. Provider Request

- `system_prompt` from `PromptComposer.compose_system`
- `user_message` from `compose_user_packet`
- `max_tokens` from model registry defaults per advisor type

### 7. Response Parse

- Primary: JSON block in provider output matching output schema.
- Fallback: markdown heading parser (`## Summary`, `## Recommendations`).
- Extract `confidence` from explicit field or heuristic (parser certainty).

### 8. Result Assembly

- Attach `memory_freshness`, `execution` metadata.
- Run `suggest_advisor_type` if keyword mismatch detected.
- Append `warnings` for stale memory, thin context, truncated sections.

---

## Caching

| Aspect | Policy |
|--------|--------|
| Key components | advisor_type, normalized question, session_context_hash, git commit, mode |
| TTL | fast: 300s, standard: 3600s, premium: 0 (disabled) |
| Invalidation | git commit change; `athena_remember`; manual `athena_index` full |
| Storage | SQLite table `consultation_cache` |
| Consensus | Never cached |

---

## Failure Recovery

```mermaid
flowchart TD
  A[Provider call fails] --> B{Retry policy}
  B -->|retryable| C[Backoff wait]
  C --> D[Same model retry]
  D -->|fail| E[Fallback model via route_with_fallback]
  E -->|fail| F[Next provider in fallback_chain]
  F -->|fail| G[Return error to Composer]
  B -->|not retryable| G
```

| Failure | Recovery |
|---------|----------|
| Rate limit | Exponential backoff; try fallback model |
| Timeout | Retry once; then fallback provider |
| Auth error | Fail immediately; no retry |
| Parse failure | Return raw content in `summary` with warning |
| Index error during consult | Proceed without memory; warn |

---

## Retries

Configured in `ExecutionPlan.retry_policy`. Max total wall time: `max_latency_ms` from plan.

---

## Logging

Structured JSON logs to stderr (MCP-safe):

```json
{
  "event": "consultation_complete",
  "consultation_id": "...",
  "advisor_type": "architecture",
  "mode": "standard",
  "latency_ms": 8420,
  "cost_usd": 0.04,
  "cache_hit": false,
  "models": ["anthropic:opus-tier"]
}
```

Never log: API keys, full file contents, full provider responses (store hash only).

**Metrics (Phase 4):** counters for consult_count, cache_hit_rate, provider_errors, index_duration.

---

## Cancellation

Phase 1: best-effort; MCP stdio may not signal disconnect.

Phase 2+: `CancellationToken` checked between pipeline stages; provider HTTP requests cancelled on token.

---

## Streaming

Phase 1: disabled; full wait.

Phase 2+ internal: provider stream consumed incrementally; parser runs on complete buffer.

Future: emit MCP progress via `ConsultStreamEvent` if host supports.

---

## Timeouts

| Stage | Default timeout |
|-------|-----------------|
| ensure_fresh / incremental index | 30s |
| context build | 10s |
| provider complete | mode-dependent (fast: 15s, standard: 60s, premium: 120s) |
| total consult | sum capped by `max_latency_ms` |

---

## Consensus Mode (Phase 5)

1. Strategy sets `num_advisors=3`, `parallel_execution=true`.
2. Model router selects 3 distinct models/providers.
3. Parallel `provider.complete()` via `asyncio.gather`.
4. `ResponseParser.merge_consensus()` produces unified result.
5. History records all provider responses in `details`.

---

## Idempotency

Same `consultation_id` header (optional future): return existing result if in-flight/completed within 60s.

Phase 1: no idempotency; each call is new UUID.

---

## Pitfalls

- Incremental index during consult can dominate latency — run async with timeout; proceed on timeout.
- Cache key must include git commit or stale advice after edits.
- Parser failure should not fail entire consult — degrade gracefully.
