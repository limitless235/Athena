# Athena v2 Engineering Specifications

Canonical implementation specifications for Project Athena. Architecture is **frozen**; these documents bridge design and code.

## Document Index

| # | Document | Scope |
|---|----------|-------|
| 1 | [repository-blueprint.md](./repository-blueprint.md) | Every file/directory: purpose, API, dependencies, tests |
| 2 | [interfaces.md](./interfaces.md) | Public class/method contracts |
| 3 | [dependency-graph.md](./dependency-graph.md) | Layering, implementation order, parallel streams |
| 4 | [data-contracts.md](./data-contracts.md) | Shared types, validation, serialization, versioning |
| 5 | [mcp-tools.md](./mcp-tools.md) | MCP tools, prompts, resources |
| 6 | [consultation-lifecycle.md](./consultation-lifecycle.md) | End-to-end consult flow |
| 7 | [provider-sdk.md](./provider-sdk.md) | Provider abstraction |
| 8 | [prompt-framework.md](./prompt-framework.md) | Prompt hierarchy and composition |
| 9 | [project-memory.md](./project-memory.md) | Memory system, SQLite, indexing |
| 10 | [strategy-engine.md](./strategy-engine.md) | Modes, execution plans, caching |
| 11 | [plugin-contract.md](./plugin-contract.md) | Cursor integration boundary |
| 12 | [advisor-profiles.md](./advisor-profiles.md) | Advisor + capability profile framework |

## Cross-Reference Conventions

- **Contracts** defined in [data-contracts.md](./data-contracts.md) are authoritative for field names/types.
- **Interfaces** in [interfaces.md](./interfaces.md) reference contract types by name.
- **MCP schemas** in [mcp-tools.md](./mcp-tools.md) map to `ConsultationRequest` / `ConsultationResult`.
- **Config files** schemas are defined in [advisor-profiles.md](./advisor-profiles.md) and [strategy-engine.md](./strategy-engine.md).

## Version

Specification set version: **1.0.0** (matches `athena.__spec_version__`).
