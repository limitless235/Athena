# Changelog

## 0.1.0 — Initial implementation

### Implemented

- Core consultation runtime with `ConsultationEngine`
- MCP server with tools: `consult`, `athena_status`, `athena_index`, `athena_remember`, `get_consultation_history`
- MCP prompts and `athena://profiles` resource
- Provider adapters: Anthropic, OpenAI, Ollama
- Capability resolver, strategy engine, and model router
- Advisor and capability profile YAML configuration
- Project memory with SQLite, incremental indexing, design decisions, consultation history
- Repository graph (module/import edges)
- Cursor plugin bundle under `plugin/`
- Unit and integration tests with CI workflow

### Remaining (future work)

- Streaming consultations
- sqlite-vec semantic retrieval
- Full symbol graph and project lore summarization
- Team knowledge sharing service
- HTTP MCP transport for team deployment

### Technical decisions

- Pydantic v2 frozen contracts as the cross-module source of truth
- Git-diff incremental indexing as the primary memory sync strategy
- Single generic `consult` MCP tool with profile-driven advisor types
