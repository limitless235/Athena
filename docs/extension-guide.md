# Extension Guide

Athena is designed so new providers, advisor profiles, capabilities, and strategy modes can be added without modifying core orchestration logic. This guide explains how to extend each extension point.

## Adding a Provider

### 1. Implement the provider interface

Create a module under `athena/providers/` that implements the `Provider` protocol in `athena/providers/provider_base.py`:

- `provider_id` — stable identifier used in `models.yaml`
- `metadata` — display name and capability flags
- `complete()` — non-streaming completion
- `complete_stream()` — streaming completion (may delegate to `complete()` initially)
- `health_check()` — availability probe for `athena_status`
- `estimate_cost()` / `estimate_tokens()` — routing helpers

Providers may import only:

- `athena.contracts.*`
- `athena.exceptions`
- `athena.providers.*`

Providers must **not** import `core/`, `memory/`, or `mcp_server/`.

### 2. Register models

Add entries to `athena/config/models.yaml`:

```yaml
my-model-id:
  provider: my_provider
  api_model: model-name
  capabilities: [architecture, fast_reasoning]
  pricing:
    input_per_1m: 1.0
    output_per_1m: 4.0
```

### 3. Register the provider instance

In `athena/bootstrap.py`, register the provider:

```python
provider_registry.register(MyProvider())
```

For distribution without editing bootstrap, a future plugin hook may load providers from entry points.

### 4. Test with mocks

Add tests under `tests/unit/test_providers.py` using `unittest.mock` or `httpx.MockTransport`. Never call live APIs in unit tests.

---

## Adding an Advisor Profile

Advisor behavior is **prompt-driven**, not code-driven.

### 1. Define the profile

Add an entry to `athena/config/profiles.yaml`:

```yaml
compliance:
  display_name: Compliance Review
  description: Regulatory and policy compliance review
  capability_profiles: [security, deep_reasoning]
  default_mode: security
  prompt_template: advisors/compliance.md
```

### 2. Create the prompt

Add `athena/prompts/advisors/compliance.md` following existing advisor prompt structure.

### 3. Optional MCP prompt

Add a discoverability prompt in `athena/mcp_server/prompts.py` so Cursor can pre-fill `advisor_type: compliance`.

### 4. Validate

Run:

```bash
python3 -m pytest tests/unit/test_capability_resolver.py -q
```

No changes to `ConsultationEngine`, `StrategyEngine`, or `ModelRouter` are required.

---

## Adding a Capability

Capabilities drive model routing scores.

### 1. Register the atomic capability

Add to `athena/config/capabilities.yaml`:

```yaml
capabilities:
  compliance_reasoning:
    description: Regulatory reasoning and policy mapping
```

### 2. Attach to capability profiles

Reference the capability in a capability profile and set `min_scores` weights.

### 3. Assign to models

Add the capability string to model entries in `models.yaml` that should be eligible.

### 4. Test routing impact

Add or extend tests in `tests/unit/test_model_router.py` to confirm the intended model is selected.

---

## Adding a Strategy Mode

Modes are **configuration templates** applied by the Strategy Engine.

### 1. Define the mode

Add to `athena/config/modes.yaml`:

```yaml
audit:
  max_cost_usd: 0.25
  max_latency_ms: 90000
  num_advisors: 1
  use_cache: false
  provider_allowlist: [anthropic]
  optimize_for: quality
```

### 2. Extend the mode type (if needed)

If the mode name is new, add it to `ConsultationMode` in `athena/contracts/base.py`.

### 3. Test the execution plan

Add a parametrized case in `tests/unit/test_strategy_engine.py` asserting:

- `max_cost_usd` / `max_latency_ms`
- cache behavior
- provider allowlist
- memory enrichment flags

The Model Router reads the resulting `ExecutionPlan`; no router code changes are needed for most modes.

---

## Architecture Rules

Layering is enforced in CI via `tests/architecture/test_layering.py`:

```text
contracts → providers → core → mcp_server → plugin
```

Forbidden imports fail the build automatically.

---

## Consultation Engine Boundaries

`ConsultationEngine` should remain an orchestrator. Do not add:

- retry/backoff logic (use `RetryExecutor`)
- cache key logic (use `StrategyEngine`)
- routing heuristics (use `ModelRouter`)
- prompt composition (use `PromptComposer`)

If `consultation_engine.py` grows beyond ~250 lines, refactor before adding features.

---

## Knowledge Graph Extensions

### Adding a language indexer

Implement symbol/import extraction in `athena/memory/indexers/{lang}.py` using the `ExtractedSymbol` dataclass from `indexers/base.py`. Register the language in `Indexer._index_symbols()`.

### Adding a graph edge type

1. Write edges via `RepositoryGraph.upsert_edge(src, dst, edge_type)`
2. Query via `RepositoryGraph.expand()` or a dedicated method
3. Document the edge type in `docs/specs/project-memory.md`

### Configuring embeddings

In `.athena/config.yaml` or via `AthenaConfig.memory_config`:

- `embedding_model`: `hash-local` (default, offline) or `openai:text-embedding-3-small`
- `embedding_dimensions`: vector size (128 for hash-local, 1536 for OpenAI)

---

## Verification Checklist

Before opening a PR for an extension:

- [ ] Unit tests added with mocked providers (no network)
- [ ] Architecture layering tests pass
- [ ] `ruff check athena tests` clean
- [ ] `python3 -m pytest -q` green
- [ ] Extension does not require edits to `ConsultationEngine` orchestration flow
