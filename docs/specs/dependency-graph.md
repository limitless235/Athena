# Document 3 — Implementation Dependency Graph

## Layered Architecture

```mermaid
flowchart TB
  subgraph L0 [Layer 0 — Foundation]
    exceptions["exceptions.py"]
    contracts["contracts/*"]
    config_loader["config/loader.py"]
  end

  subgraph L1 [Layer 1 — Config & Registry]
    cap_registry["capabilities/registry.py"]
    cap_scoring["capabilities/scoring.py"]
    cap_profiles["capabilities/profiles.py"]
    prompt_loader["prompts/loader.py"]
  end

  subgraph L2 [Layer 2 — Infrastructure]
    history_store["history/store.py"]
    provider_base["providers/provider_base.py"]
    token_budget["core/token_budget.py"]
    cache["core/cache.py"]
  end

  subgraph L3 [Layer 3 — Providers & Memory]
    providers["providers/*.py"]
    repo_graph["memory/repository_graph.py"]
    consultation_mem["memory/consultation_memory.py"]
    indexer["memory/indexer.py"]
    project_memory["memory/project_memory.py"]
  end

  subgraph L4 [Layer 4 — Core Pipeline]
    capability_resolver["core/capability_resolver.py"]
    strategy_engine["core/strategy_engine.py"]
    model_router["core/model_router.py"]
    context_builder["core/context_builder.py"]
    response_parser["core/response_parser.py"]
  end

  subgraph L5 [Layer 5 — Orchestration]
    consultation_engine["core/consultation_engine.py"]
  end

  subgraph L6 [Layer 6 — Host Integration]
    mcp_tools["mcp_server/tools.py"]
    mcp_resources["mcp_server/resources.py"]
    mcp_prompts["mcp_server/prompts.py"]
    mcp_server["mcp_server/server.py"]
  end

  L0 --> L1 --> L2 --> L3 --> L4 --> L5 --> L6
```

## Dependency Rules

1. **No upward imports** — lower layers never import higher layers.
2. **No cycles** — enforced by import lint (ruff/isort) in CI.
3. **`mcp_server/`** may only import `consultation_engine`, `project_memory`, `history`, `config`, `contracts`.
4. **`providers/`** may not import `core/`, `memory/`, or `mcp_server/`.
5. **`memory/`** may not import `core/` (except via protocols in `contracts/` if needed).

---

## Implementation Order

### Wave 1 — Foundation (Week 1, critical path start)

| Order | Module | Depends on | Milestone |
|-------|--------|------------|-----------|
| 1.1 | `pyproject.toml`, package layout | — | Repo scaffold |
| 1.2 | `athena/exceptions.py` | — | Error taxonomy |
| 1.3 | `athena/contracts/*` | exceptions | All types defined |
| 1.4 | `athena/config/loader.py` | contracts | YAML loading |
| 1.5 | `config/*.yaml` schemas | loader | Static config |

**Milestone M1:** Config loads; contracts serialize/deserialize.

### Wave 2 — Registries (parallel with late Wave 1)

| Order | Module | Depends on |
|-------|--------|------------|
| 2.1 | `capabilities/registry.py` | config |
| 2.2 | `capabilities/scoring.py` | registry |
| 2.3 | `capabilities/profiles.py` | registry, scoring |
| 2.4 | `prompts/loader.py` | config |

**Milestone M2:** Advisor profiles resolve to capability vectors.

### Wave 3 — Provider SDK (parallel stream A)

| Order | Module | Depends on |
|-------|--------|------------|
| 3.1 | `providers/provider_base.py` | contracts |
| 3.2 | `providers/anthropic.py` | provider_base |
| 3.3 | `providers/openai.py` | provider_base |
| 3.4 | `providers/registry.py` | all providers |

**Milestone M3:** Single provider call works in isolation test.

### Wave 4 — Infrastructure (parallel stream B)

| Order | Module | Depends on |
|-------|--------|------------|
| 4.1 | `core/token_budget.py` | contracts |
| 4.2 | `core/cache.py` | contracts |
| 4.3 | `history/store.py` | contracts, SQLite |

**Milestone M4:** Cache round-trip; history write/read.

### Wave 5 — Memory (parallel stream C, after 4.3)

| Order | Module | Depends on |
|-------|--------|------------|
| 5.1 | `memory/repository_graph.py` | contracts, SQLite |
| 5.2 | `memory/indexer.py` | repository_graph, git |
| 5.3 | `memory/consultation_memory.py` | history/store |
| 5.4 | `memory/project_memory.py` | all memory modules |

**Milestone M5:** Index repo; retrieve snapshot.

### Wave 6 — Core Pipeline (critical path, sequential)

| Order | Module | Depends on |
|-------|--------|------------|
| 6.1 | `core/capability_resolver.py` | profiles, registry |
| 6.2 | `core/strategy_engine.py` | contracts, config modes |
| 6.3 | `core/model_router.py` | scoring, providers registry, config models |
| 6.4 | `core/context_builder.py` | project_memory, token_budget, prompt_loader |
| 6.5 | `core/response_parser.py` | contracts |

**Milestone M6:** Pipeline stages unit-tested in isolation.

### Wave 7 — Orchestration

| Order | Module | Depends on |
|-------|--------|------------|
| 7.1 | `core/consultation_engine.py` | all Wave 6 + cache + history |

**Milestone M7:** End-to-end consult without MCP.

### Wave 8 — MCP Host

| Order | Module | Depends on |
|-------|--------|------------|
| 8.1 | `mcp_server/tools.py` | consultation_engine, project_memory |
| 8.2 | `mcp_server/resources.py` | profiles |
| 8.3 | `mcp_server/prompts.py` | profiles |
| 8.4 | `mcp_server/server.py` | all mcp_server |

**Milestone M8:** Cursor MCP integration works.

### Wave 9 — Plugin & Docs

| Order | Module | Depends on |
|-------|--------|------------|
| 9.1 | `plugin/*` | mcp_server stable |
| 9.2 | Integration tests | M8 |

**Milestone M9:** Plugin installable; Phase 1 complete.

---

## Critical Path

```
contracts → config/loader → capabilities/profiles → capability_resolver
           → strategy_engine → model_router → providers
           → context_builder → project_memory → consultation_engine
           → mcp_server/server.py
```

**Bottleneck modules:** `consultation_engine.py`, `project_memory.py`, `context_builder.py`.

---

## Parallel Work Streams

| Stream | Engineers | Modules | Can start after |
|--------|-----------|---------|-----------------|
| **A — Providers** | 1 | `providers/*` | contracts |
| **B — Memory** | 1 | `memory/*`, `history/*` | contracts, SQLite schema |
| **C — Config/Profiles** | 1 | `capabilities/*`, `prompts/*`, YAML | config loader |
| **D — Core pipeline** | 1–2 | `core/*` except engine | M2, M3, M5 |
| **E — MCP/Plugin** | 1 | `mcp_server/*`, `plugin/*` | M7 |

Maximum parallelism: **3 engineers** after Wave 1 (Streams A, B, C), then **2** for core + MCP.

---

## Modules Safe to Mock

All `core/` modules accept interfaces (see [interfaces.md](./interfaces.md)) enabling parallel development:

- `ConsultationEngine` tests mock `ProjectMemory`, `ProviderRegistry`, `HistoryStore`
- `ModelRouter` tests mock `ProviderRegistry` with fake capability maps
- `ContextBuilder` tests mock `ProjectMemory` with fixture snapshots

---

## Pitfalls

| Pitfall | Prevention |
|---------|------------|
| `project_memory` importing `consultation_engine` | Protocol interfaces in `contracts/protocols.py` |
| Provider-specific types leaking into `core/` | Only `ProviderRequest`/`ProviderResponse` cross boundary |
| Circular config loading | `loader.py` loads all YAML once at startup; immutable registries |
| MCP schema drift from contracts | Generate MCP JSON Schema from Pydantic models |

---

## Expected Milestones Summary

| Milestone | Deliverable | Phase |
|-----------|-------------|-------|
| M1 | Contracts + config | 1 |
| M3 | One provider works | 1 |
| M7 | E2E consult in Python test | 1 |
| M8 | Cursor MCP consult | 1 |
| M5 | Project memory indexing | 3 |
| M9 | Full plugin + 2 providers + routing | 2 |
