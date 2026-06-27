# Document 10 — Strategy Engine Specification

**Module:** `athena/core/strategy_engine.py`

Transforms `CapabilityVector` + `ConsultationRequest` into `ExecutionPlan`. Does **not** select specific models (Model Router's job).

---

## Responsibilities

| Owns | Does not own |
|------|--------------|
| Mode template selection | Model capability scoring |
| Budget/latency limits | Provider API calls |
| Cache lookup decision | Context building |
| Retry/fallback policy selection | Capability inference |
| Consensus parallelism flags | |

---

## Modes

Defined declaratively in `config/modes.yaml`:

```yaml
schema_version: "1.0.0"

modes:
  standard:
    max_cost_usd: 0.50
    max_latency_ms: 60000
    num_advisors: 1
    use_cache: true
    cache_ttl_seconds: 3600
    skip_memory_enrichment: false
    parallel_execution: false

  fast:
    max_cost_usd: 0.10
    max_latency_ms: 15000
    num_advisors: 1
    use_cache: true
    cache_ttl_seconds: 300
    skip_memory_enrichment: true
    parallel_execution: false
    prefer_capabilities: [fast_reasoning, lowest_latency]

  budget:
    max_cost_usd: 0.05
    max_latency_ms: 45000
    num_advisors: 1
    use_cache: true
    optimize_for: cost

  premium:
    max_cost_usd: 2.00
    max_latency_ms: 120000
    num_advisors: 1
    use_cache: false
    optimize_for: quality

  local_first:
    max_cost_usd: 0.50
    max_latency_ms: 60000
    fallback_chain: [ollama, anthropic, openai]
    require_local_attempt: true

  security:
    max_cost_usd: 0.50
    max_latency_ms: 60000
    provider_allowlist: [anthropic, openai]  # no data to local
    privacy_redact: true

  consensus:
    max_cost_usd: 1.50
    max_latency_ms: 120000
    num_advisors: 3
    parallel_execution: true
    use_cache: false
    min_distinct_providers: 2
```

Request `constraints` override mode defaults (min of budgets, intersection of allowlists).

---

## Execution Plan Construction

```python
async def plan(
    capability_vector: CapabilityVector,
    request: ConsultationRequest,
    memory_freshness: MemoryFreshness | None,
) -> ExecutionPlan | CachedResult:
```

### Algorithm

1. Resolve effective mode: `request.mode` or `advisor_profile.default_mode`.
2. Load mode template from `ModeRegistry`.
3. Merge `request.constraints` over template.
4. If `use_cache`: compute `CacheKey`; return cached `ConsultationResult` wrapped if hit.
5. Apply mode modifiers to capability vector hints (`prefer_capabilities`, `optimize_for`).
6. Build `RetryPolicy` from mode + global config.
7. Build `fallback_chain` from mode or global default.
8. If `memory_freshness.commits_behind > threshold` and not fast mode: set warning flag (not blocking).
9. Return `ExecutionPlan`.

---

## Budget Policies

| Policy | Behavior |
|--------|----------|
| Hard cap | `total_cost_usd` must not exceed `max_cost_usd`; router selects cheaper models |
| Pre-flight estimate | Model router returns estimate; engine rejects before provider call if over budget |
| Accumulated spend | Optional session budget in `.athena/config.yaml` (Phase 4) |

Raises `BudgetExceededError` with suggested mode downgrade.

---

## Retry Policies

Default:

```yaml
retry:
  max_attempts: 3
  backoff_ms: [500, 2000, 8000]
  retry_on: [rate_limit, timeout, server_error]
  fail_fast_on: [auth_error, invalid_request]
```

Consensus mode: retry per advisor independently; require 2/3 success minimum (Phase 5).

---

## Fallback Chains

`local_first`: try Ollama first → if unhealthy or low confidence, cloud fallback.

Chain in `ExecutionPlan.fallback_chain` — Model Router tries in order after primary failure.

---

## Consensus Mode (Phase 5)

| Setting | Value |
|---------|-------|
| `num_advisors` | 3 |
| `parallel_execution` | true |
| `min_distinct_providers` | 2 |
| Model Router | select diverse models (different providers) |
| Merge | `ResponseParser.merge_consensus()` |

Strategy sets flags; router enforces diversity constraint.

---

## Caching Policy

| Mode | Cache |
|------|-------|
| standard, fast, budget | yes |
| premium, consensus | no |
| security | yes, but redact sensitive fields in stored result |

Cache key includes git commit. On miss, store after successful consult.

**Cached answer reuse:** Strategy returns cached result before context build — significant latency win.

---

## Decision Matrix

| Condition | Mode adjustment |
|-----------|---------------|
| `require_local=true` in constraints | force local_first behavior |
| No cloud API keys configured | restrict to ollama; warn |
| `commits_behind > 10` | add warning; optional auto-index trigger |
| Question length < 50 chars | suggest more context in warnings |
| advisor_type mismatch keywords | set `suggested_advisor_type` flag for result |

---

## Configuration Format

`config/modes.yaml` — validated by Pydantic `ModeRegistry` at startup.

Project override: `.athena/modes.yaml` merged (project wins on key conflict).

---

## Interface

See `StrategyEngine` in [interfaces.md](./interfaces.md).

---

## Testing

| Test | Assert |
|------|--------|
| mode merge | constraints override template |
| cache hit | returns without ExecutionPlan |
| budget reject | raises before routing |
| local_first | fallback_chain order preserved |
| security mode | allowlist excludes ollama |

---

## Pitfalls

- Do not select models here — leaks router responsibility.
- Consensus before Phase 5: gate with feature flag; return error if mode=consensus without flag.
- Cache of security consultations must redact paths if `privacy_redact`.

---

## Extension Points

- New mode: YAML entry only.
- New optimize_for strategy: add scorer weight in `capabilities/scoring.py`, referenced by mode.
