# Document 1 — Repository Blueprint

Complete file-level specification for the Athena v2 repository. Package name: **`athena`**.

**Complexity legend:** S = small (<200 LOC), M = medium (200–500), L = large (500+).

---

## Root

### `pyproject.toml`

| Attribute | Value |
|-----------|-------|
| **Purpose** | Package metadata, dependencies, entry points, tool config |
| **Responsibility** | Define installable package; script `athena-mcp = athena.mcp_server.server:main` |
| **Public API** | — |
| **Exports** | — |
| **Imports** | — |
| **Imported by** | pip, CI |
| **Must never import** | — |
| **Future** | Optional extras: `[ollama]`, `[dev]`, `[vec]` |
| **Complexity** | S |
| **Tests** | CI validates `pip install -e .` |

### `README.md`

| Attribute | Value |
|-----------|-------|
| **Purpose** | Project overview, quickstart, links to specs |
| **Responsibility** | User-facing intro; Cursor install steps |
| **Future** | Badges, demo gif |
| **Complexity** | S |

### `LICENSE`

| Attribute | Value |
|-----------|-------|
| **Purpose** | MIT license |
| **Complexity** | S |

### `.gitignore`

| Attribute | Value |
|-----------|-------|
| **Purpose** | Ignore `.athena/memory.db`, `__pycache__`, `.venv`, etc. |
| **Complexity** | S |

### `athena.yaml.example`

| Attribute | Value |
|-----------|-------|
| **Purpose** | Example project-level Athena config (index scope, retention) |
| **Responsibility** | Copied to `.athena/config.yaml` by user |
| **Future** | Multi-root workspaces |
| **Complexity** | S |

---

## `athena/` — Package Root

### `athena/__init__.py`

| Attribute | Value |
|-----------|-------|
| **Purpose** | Package marker; version constants |
| **Exports** | `__version__`, `__spec_version__` |
| **Imports** | — |
| **Imported by** | all submodules |
| **Must never import** | core, mcp_server, providers |
| **Complexity** | S |
| **Tests** | version string present |

### `athena/bootstrap.py`

| Attribute | Value |
|-----------|-------|
| **Purpose** | Dependency injection factory |
| **Responsibility** | Wire all components; `create_athena_runtime()` |
| **Exports** | `create_athena_runtime`, `AthenaRuntime` |
| **Imports** | core.*, memory.*, providers.*, capabilities.*, config.loader, history.store |
| **Imported by** | mcp_server/server.py, cli (future), tests |
| **Must never import** | mcp_server |
| **Future** | Plugin extension loading |
| **Complexity** | M |
| **Tests** | runtime creation with temp workspace; mock providers |

### `athena/exceptions.py`

| Attribute | Value |
|-----------|-------|
| **Purpose** | Exception hierarchy |
| **Exports** | All `AthenaError` subclasses |
| **Imports** | — |
| **Imported by** | all layers |
| **Must never import** | any athena module |
| **Complexity** | S |
| **Tests** | `to_dict()` serialization per exception |

---

## `athena/contracts/`

Immutable data types (Pydantic). See [data-contracts.md](./data-contracts.md).

### `athena/contracts/__init__.py`

| **Exports** | Re-export all public contract types |
| **Imported by** | all layers |
| **Complexity** | S |

### `athena/contracts/requests.py`

| **Purpose** | ConsultationRequest, SessionContext, ConsultConstraints |
| **Exports** |上述 types |
| **Imports** | pydantic |
| **Imported by** | core, mcp_server, tests |
| **Must never import** | core, providers, memory |
| **Complexity** | M |
| **Tests** | validation, serialization, path normalization |

### `athena/contracts/results.py`

| **Purpose** | ConsultationResult, ParsedAdvice, MemoryFreshness, ExecutionMetadata |
| **Complexity** | M |
| **Tests** | schema_version, confidence bounds |

### `athena/contracts/planning.py`

| **Purpose** | CapabilityVector, ExecutionPlan, RoutingDecision, RetryPolicy, ModelRef |
| **Complexity** | M |
| **Tests** | frozen immutability |

### `athena/contracts/context.py`

| **Purpose** | ConsultationContext, ContextSection, ProviderRequest, ProviderResponse, TokenUsage |
| **Complexity** | M |
| **Tests** | round-trip JSON |

### `athena/contracts/memory.py`

| **Purpose** | ProjectMemorySnapshot, DesignDecision, GraphSlice, IndexStatus, HistoryEntry |
| **Complexity** | M |
| **Tests** | HistoryEntry serialization |

### `athena/contracts/profiles.py`

| **Purpose** | AdvisorProfile, CapabilityProfile Pydantic models |
| **Complexity** | S |
| **Tests** | extends validation |

### `athena/contracts/cancellation.py`

| **Purpose** | CancellationToken |
| **Complexity** | S |
| **Tests** | cancel propagation |

### `athena/contracts/protocols.py`

| **Purpose** | typing.Protocol interfaces for DI |
| **Exports** | Provider, MemoryStoreProtocol (optional) |
| **Complexity** | S |
| **Tests** | structural subtyping checks |

---

## `athena/config/`

### `athena/config/loader.py`

| **Purpose** | Load and merge YAML config files |
| **Exports** | `load_config`, `AthenaConfig`, `ModeRegistry`, `ModelRegistry` |
| **Imports** | contracts, yaml, pathlib |
| **Imported by** | bootstrap, core, capabilities |
| **Must never import** | core, mcp_server, providers implementations |
| **Future** | Remote config (team server) |
| **Complexity** | M |
| **Tests** | merge precedence; invalid YAML; missing files |

### `athena/config/models.yaml`

| **Purpose** | Model registry (provider, api_model, capabilities, pricing) |
| **Responsibility** | Declarative model definitions |
| **Imported by** | loader |
| **Complexity** | S (data) |
| **Tests** | schema validation test loads file |

### `athena/config/modes.yaml`

| **Purpose** | Consultation mode templates |
| **See** | [strategy-engine.md](./strategy-engine.md) |
| **Complexity** | S (data) |

### `athena/config/capabilities.yaml`

| **Purpose** | Atomic capabilities + capability profiles |
| **Complexity** | S (data) |

### `athena/config/profiles.yaml`

| **Purpose** | Bundled advisor profiles |
| **See** | [advisor-profiles.md](./advisor-profiles.md) |
| **Complexity** | S (data) |

---

## `athena/capabilities/`

### `athena/capabilities/registry.py`

| **Purpose** | Atomic capability registry |
| **Exports** | `CapabilityRegistry` |
| **Imports** | config.loader, contracts |
| **Imported by** | profiles, scoring, capability_resolver |
| **Must never import** | core, providers |
| **Complexity** | S |
| **Tests** | load capabilities; unknown id |

### `athena/capabilities/profiles.py`

| **Purpose** | AdvisorProfileRegistry — load, merge, validate profiles |
| **Exports** | `AdvisorProfileRegistry` |
| **Imports** | registry, config.loader, contracts |
| **Imported by** | bootstrap, capability_resolver, mcp resources |
| **Must never import** | core.consultation_engine |
| **Future** | Org profile paths |
| **Complexity** | M |
| **Tests** | extends, merge layers, validation errors |

### `athena/capabilities/scoring.py`

| **Purpose** | Score models against CapabilityVector |
| **Exports** | `CapabilityScorer` |
| **Imports** | contracts, config.loader |
| **Imported by** | model_router |
| **Must never import** | providers.* implementations |
| **Future** | ML-based reranking |
| **Complexity** | M |
| **Tests** | ranking order; weight math; tie-break |

---

## `athena/core/`

### `athena/core/consultation_engine.py`

| **Purpose** | Orchestrate full consultation pipeline |
| **Exports** | `ConsultationEngine` |
| **Imports** | all core modules, memory, providers registry, history, cache, contracts |
| **Imported by** | bootstrap, mcp_server/tools |
| **Must never import** | mcp_server |
| **Future** | consult_stream, consensus |
| **Complexity** | L |
| **Tests** | E2E with mocks; error paths; cache hit; retry |

### `athena/core/capability_resolver.py`

| **Purpose** | Map advisor_type → CapabilityVector |
| **Exports** | `CapabilityResolver` |
| **Imports** | profiles, registry, contracts |
| **Imported by** | consultation_engine |
| **Must never import** | context_builder, providers |
| **Complexity** | S |
| **Tests** | resolve; suggest_advisor_type |

### `athena/core/strategy_engine.py`

| **Purpose** | Produce ExecutionPlan; cache check |
| **Exports** | `StrategyEngine` |
| **See** | [strategy-engine.md](./strategy-engine.md) |
| **Imports** | cache, config.loader, contracts |
| **Imported by** | consultation_engine |
| **Must never import** | providers, context_builder |
| **Complexity** | M |
| **Tests** | each mode; budget reject; cache hit |

### `athena/core/model_router.py`

| **Purpose** | Select models given vector + plan |
| **Exports** | `ModelRouter` |
| **Imports** | scoring, config.loader, providers.registry, contracts |
| **Imported by** | consultation_engine |
| **Must never import** | context_builder, project_memory |
| **Future** | Consensus diversity constraint |
| **Complexity** | M |
| **Tests** | routing; fallback; no eligible model; health filter |

### `athena/core/context_builder.py`

| **Purpose** | Merge session + memory into ConsultationContext |
| **Exports** | `ContextBuilder` |
| **Imports** | project_memory, prompts.composer, token_budget, contracts |
| **Imported by** | consultation_engine |
| **Must never import** | providers, model_router |
| **Complexity** | L |
| **Tests** | section priorities; truncation; missing files |

### `athena/core/response_parser.py`

| **Purpose** | Parse provider output → ParsedAdvice |
| **Exports** | `ResponseParser` |
| **Imports** | contracts |
| **Imported by** | consultation_engine |
| **Must never import** | providers |
| **Future** | merge_consensus |
| **Complexity** | M |
| **Tests** | JSON parse; markdown fallback; merge |

### `athena/core/token_budget.py`

| **Purpose** | Token counting and section allocation |
| **Exports** | `TokenBudgetManager`, `TokenCounter` |
| **Imports** | contracts |
| **Imported by** | context_builder |
| **Must never import** | providers, memory |
| **Complexity** | M |
| **Tests** | allocation order; truncate flags |

### `athena/core/cache.py`

| **Purpose** | Consultation result cache |
| **Exports** | `ConsultationCache`, `CacheKey` builder |
| **Imports** | contracts, memory.store or history |
| **Imported by** | strategy_engine, consultation_engine |
| **Must never import** | providers |
| **Complexity** | M |
| **Tests** | key determinism; TTL expiry; invalidate |

---

## `athena/memory/`

### `athena/memory/store.py`

| **Purpose** | SQLite connection, migrations, transactions |
| **Exports** | `MemoryStore` |
| **See** | [project-memory.md](./project-memory.md) |
| **Imports** | aiosqlite, contracts |
| **Imported by** | project_memory, indexer, cache, history |
| **Must never import** | core, mcp_server |
| **Complexity** | M |
| **Tests** | migrate; concurrent writes; corrupt recovery |

### `athena/memory/migrations/001_initial.sql`

| **Purpose** | Initial schema |
| **Complexity** | S (data) |

### `athena/memory/project_memory.py`

| **Purpose** | Facade for memory operations |
| **Exports** | `ProjectMemory` |
| **Imports** | store, indexer, repository_graph, contracts |
| **Imported by** | context_builder, consultation_engine, mcp tools |
| **Must never import** | consultation_engine |
| **Complexity** | L |
| **Tests** | ensure_fresh; snapshot; remember |

### `athena/memory/indexer.py`

| **Purpose** | Git-based indexing orchestration |
| **Exports** | `Indexer` |
| **Imports** | store, repository_graph, indexers.* |
| **Imported by** | project_memory |
| **Must never import** | core |
| **Future** | File watcher trigger |
| **Complexity** | L |
| **Tests** | incremental; full; delete handling |

### `athena/memory/indexers/base.py`

| **Purpose** | LanguageIndexer protocol |
| **Exports** | `LanguageIndexer`, `ImportExtractor` |
| **Complexity** | S |

### `athena/memory/indexers/python.py`

| **Purpose** | Python AST import extraction |
| **Exports** | `PythonIndexer` |
| **Complexity** | M |
| **Tests** | import parsing fixtures |

### `athena/memory/indexers/typescript.py`

| **Purpose** | TS/JS import extraction (regex + optional tree-sitter) |
| **Complexity** | M |
| **Tests** | esm/cjs imports |

### `athena/memory/repository_graph.py`

| **Purpose** | Graph queries over SQLite edges |
| **Exports** | `RepositoryGraph` |
| **Imports** | store, contracts |
| **Imported by** | project_memory, context_builder |
| **Complexity** | M |
| **Tests** | neighbors; layer violations (Phase 5) |

### `athena/memory/consultation_memory.py`

| **Purpose** | Query/format prior consultations |
| **Exports** | `ConsultationMemory` |
| **Imports** | store, history.store, contracts |
| **Imported by** | project_memory, context_builder |
| **Complexity** | M |
| **Tests** | summarize_for_context; query filters |

---

## `athena/providers/`

### `athena/providers/provider_base.py`

| **Purpose** | Provider protocol, shared utilities |
| **Exports** | `Provider` protocol, base error mapping |
| **See** | [provider-sdk.md](./provider-sdk.md) |
| **Imports** | contracts |
| **Imported by** | all provider adapters, registry |
| **Must never import** | core |
| **Complexity** | M |

### `athena/providers/anthropic.py`

| **Exports** | `AnthropicProvider` |
| **Complexity** | M |
| **Tests** | mock API; streaming; auth error |

### `athena/providers/openai.py`

| **Exports** | `OpenAIProvider` |
| **Complexity** | M |
| **Tests** | mock API |

### `athena/providers/google.py`

| **Exports** | `GoogleProvider` |
| **Complexity** | M |
| **Tests** | mock API |

### `athena/providers/ollama.py`

| **Exports** | `OllamaProvider` |
| **Complexity** | M |
| **Tests** | mock local server |

### `athena/providers/deepseek.py`

| **Purpose** | Optional; same pattern as openai |
| **Complexity** | M |
| **Phase** | 4+ |

### `athena/providers/registry.py`

| **Purpose** | Provider instance registry |
| **Exports** | `ProviderRegistry` |
| **Imported by** | bootstrap, model_router, consultation_engine |
| **Complexity** | S |
| **Tests** | get; list_available |

---

## `athena/prompts/`

### `athena/prompts/loader.py`

| **Purpose** | Load markdown prompts with frontmatter |
| **Exports** | `PromptLoader` |
| **Complexity** | S |
| **Tests** | frontmatter parse; missing file |

### `athena/prompts/composer.py`

| **Purpose** | Compose system + user prompts |
| **Exports** | `PromptComposer` |
| **See** | [prompt-framework.md](./prompt-framework.md) |
| **Imports** | loader, contracts |
| **Imported by** | context_builder |
| **Complexity** | M |
| **Tests** | hierarchy; overrides; snapshot tests |

### `athena/prompts/system/*.md`

| **Purpose** | Base, safety, output-schema prompts |
| **Complexity** | S (content) |

### `athena/prompts/advisors/*.md`

| **Purpose** | Per-advisor system prompts |
| **Complexity** | S (content each) |

### `athena/prompts/capabilities/*.md`

| **Purpose** | Capability addon prompts |
| **Complexity** | S (content) |

### `athena/prompts/user/packet_template.md`

| **Purpose** | Jinja2 user message template |
| **Complexity** | S |

---

## `athena/history/`

### `athena/history/store.py`

| **Purpose** | Consultation history persistence |
| **Exports** | `HistoryStore` |
| **Imports** | memory.store or separate tables, contracts |
| **Imported by** | consultation_engine, mcp tools |
| **Complexity** | M |
| **Tests** | append; list filters; get by id |

---

## `athena/mcp_server/`

### `athena/mcp_server/server.py`

| **Purpose** | MCP stdio/HTTP entry point |
| **Exports** | `main()` |
| **Imports** | bootstrap, tools, resources, prompts |
| **Imported by** | `python -m athena.mcp_server.server` |
| **Must never import** | provider implementations directly |
| **Future** | HTTP transport |
| **Complexity** | M |
| **Tests** | integration with MCP client mock |

### `athena/mcp_server/tools.py`

| **Purpose** | Register and handle MCP tools |
| **Exports** | `register_tools(server, runtime)` |
| **See** | [mcp-tools.md](./mcp-tools.md) |
| **Imports** | contracts, runtime |
| **Complexity** | M |
| **Tests** | each tool handler; error mapping |

### `athena/mcp_server/resources.py`

| **Purpose** | MCP resources (profiles, models, status) |
| **Exports** | `register_resources` |
| **Complexity** | S |
| **Tests** | athena://profiles content |

### `athena/mcp_server/prompts.py`

| **Purpose** | MCP prompt templates |
| **Exports** | `register_prompts` |
| **Complexity** | S |
| **Tests** | prompt argument schemas |

### `athena/mcp_server/schema.py`

| **Purpose** | Generate JSON Schema from Pydantic for MCP |
| **Exports** | `tool_schemas()` |
| **Complexity** | S |
| **Tests** | schema matches contracts |

---

## `plugin/`

### `plugin/.cursor-plugin/plugin.json`

| **Purpose** | Cursor marketplace manifest |
| **See** | [plugin-contract.md](./plugin-contract.md) |
| **Complexity** | S |

### `plugin/.mcp.json`

| **Purpose** | MCP server launch config |
| **Complexity** | S |

### `plugin/rules/athena-consultation.mdc`

| **Purpose** | Cursor Rule for consult invocation |
| **Complexity** | S (content) |

### `plugin/skills/athena-consult/SKILL.md`

| **Purpose** | Consultation playbook skill |
| **Complexity** | S (content) |

### `plugin/INSTRUCTIONS.md`

| **Purpose** | MCP discovery help for agents |
| **Complexity** | S |

---

## `docs/specs/`

| **Purpose** | Engineering specifications (this document set) |
| **Complexity** | — |

---

## `tests/`

### `tests/conftest.py`

| **Purpose** | Shared fixtures: temp workspace, mock provider, in-memory SQLite |
| **Complexity** | M |

### `tests/unit/`

Mirror `athena/` structure. One test module per production module.

### `tests/integration/`

| File | Tests |
|------|-------|
| `test_consult_e2e.py` | Full pipeline with mock provider |
| `test_mcp_tools.py` | MCP tool round-trip |
| `test_indexer_git.py` | Real git repo fixture |

### `tests/fixtures/`

Sample repos (minimal Python/TS projects), golden prompts, provider responses.

---

## Dependency Summary Diagram

```mermaid
flowchart BT
  mcp[mcp_server] --> bootstrap
  bootstrap --> core
  bootstrap --> memory
  bootstrap --> providers
  bootstrap --> capabilities
  bootstrap --> config
  bootstrap --> history
  core --> memory
  core --> providers
  core --> capabilities
  core --> prompts
  core --> contracts
  memory --> contracts
  providers --> contracts
  capabilities --> contracts
  capabilities --> config
  config --> contracts
  mcp --> contracts
```

---

## Modules That Must Never Cross-Import

| From | Must never import |
|------|-------------------|
| `contracts/` | any athena application module |
| `providers/` | `core/`, `memory/`, `mcp_server/` |
| `memory/` | `core/`, `mcp_server/` |
| `capabilities/` | `core/`, `providers/` impl |
| `core/` | `mcp_server/` |
| `config/loader` | `core/`, `providers/` impl |

---

## Estimated Total Complexity

| Layer | Files | Effort share |
|-------|-------|--------------|
| contracts + config | ~15 | 15% |
| capabilities + prompts | ~12 | 10% |
| providers | ~6 | 15% |
| memory | ~10 | 25% |
| core | ~8 | 25% |
| mcp + plugin | ~8 | 10% |

Critical path files: `consultation_engine.py`, `context_builder.py`, `project_memory.py`, `indexer.py`, `mcp_server/server.py`.
