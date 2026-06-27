# Document 11 — Plugin Contract

Integration boundary between **Cursor** (host) and **Athena** (consultation runtime).

---

## What Cursor Provides

| Capability | Description |
|------------|-------------|
| MCP host | Invokes tools, prompts, resources |
| `${workspaceFolder}` | Project root path in `mcp.json` |
| Environment interpolation | `${env:API_KEY}` in MCP config |
| Agent session | Composer decides when to call Athena |
| Rules / Skills | Steer consultation behavior |
| Tool approval UI | User approves MCP calls (configurable) |
| Output panel | MCP logs for debugging |

Cursor does **not** provide:

- Composer internal state API
- Automatic consultation triggers (deterministic)
- Custom panel for Athena history (Phase 1)

---

## What Athena Expects

| Expectation | Required |
|-------------|----------|
| Valid git repository | Recommended; optional with degraded memory |
| Workspace root readable | Yes |
| Write access to `.athena/` | Yes |
| Provider API keys (cloud modes) | Per provider env vars |
| `consult` receives `session_context` | Strongly recommended via Rules |
| Python 3.11+ on PATH | Yes (stdio transport) |
| Network (cloud providers) | Per mode; local_first may deny |

---

## What Athena Guarantees

| Guarantee | Detail |
|-----------|--------|
| **No code edits** | MCP tools never write source files |
| **Structured responses** | `ConsultationResult` schema stable within major version |
| **Advisory only** | Prompts enforce no implementation commands |
| **Local-first storage** | Default: data in `.athena/` only |
| **Secret safety** | Keys never logged or returned |
| **Graceful degradation** | Consult works without memory index (with warnings) |
| **Backward compatible MCP** | Additive schema changes in minor releases |

Athena does **not** guarantee:

- Composer will call tools without Rules/Skill guidance
- Sub-second consult latency
- Identical answers across providers/models

---

## Failure Handling

| Failure | Host experience | Athena behavior |
|---------|-----------------|-----------------|
| Unknown advisor_type | Tool error JSON | Lists valid profiles |
| Provider down | Tool error, retryable | Retry + fallback |
| Index timeout | Success + warning | Partial memory |
| Missing API key | Tool error, not retryable | Clear message which env var |
| MCP server crash | Cursor shows MCP error | Logs to stderr; isolate failure |

Composer must handle errors and decide whether to retry or proceed without advice.

---

## Workspace Assumptions

- Single workspace root per MCP server instance.
- Paths in `session_context.relevant_files` are relative to workspace root.
- Athena resolves symlinks; stores canonical relative paths.
- Multi-root workspaces (Phase 4): use first root or `ATHENA_WORKSPACE_ROOT` env override.

---

## Environment Variables

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `ANTHROPIC_API_KEY` | if using anthropic | — | Provider auth |
| `OPENAI_API_KEY` | if using openai | — | Provider auth |
| `GOOGLE_API_KEY` | if using google | — | Provider auth |
| `OLLAMA_HOST` | no | `http://localhost:11434` | Local provider |
| `ATHENA_DATA_DIR` | no | `{workspace}/.athena` | Data directory |
| `ATHENA_LOG_LEVEL` | no | `INFO` | Logging |
| `ATHENA_ORG_PROMPTS` | no | — | Org prompt overrides |
| `ATHENA_MCP_TOKEN` | HTTP only | — | Bearer auth |
| `ATHENA_WORKSPACE_ROOT` | no | `${workspaceFolder}` | Root override |

---

## Plugin Lifecycle

### Cursor Plugin Bundle

```text
plugin/
├── .cursor-plugin/
│   └── plugin.json
├── .mcp.json
├── rules/
│   └── athena-consultation.mdc
└── skills/
    └── athena-consult/
        └── SKILL.md
```

**plugin.json:**

```json
{
  "name": "athena",
  "version": "1.0.0",
  "mcpServers": "./.mcp.json"
}
```

**`.mcp.json`:**

```json
{
  "mcpServers": {
    "athena": {
      "command": "python",
      "args": ["-m", "athena.mcp_server.server"],
      "env": {
        "ANTHROPIC_API_KEY": "${env:ANTHROPIC_API_KEY}",
        "ATHENA_WORKSPACE_ROOT": "${workspaceFolder}"
      }
    }
  }
}
```

---

## MCP Startup

1. Cursor spawns stdio process: `python -m athena.mcp_server.server`
2. Server reads `ATHENA_WORKSPACE_ROOT`
3. `bootstrap.create_athena_runtime(workspace_root)`
4. Load config YAML, profiles, models, modes
5. `MemoryStore.initialize()` + migrate
6. Register MCP tools, prompts, resources
7. Ready for `tools/list`

**Cold start target:** < 2s for repos without immediate full index.

**Lazy index:** Do not full-index on startup; index on first `consult` or explicit `athena_index`.

---

## Shutdown

- On MCP process SIGTERM: `runtime.shutdown()` — flush SQLite WAL, close connections.
- In-flight consult: best-effort complete; 5s grace timeout.

---

## Project Switching

Each Cursor workspace has independent `.athena/`. New MCP server process per workspace session (stdio model).

Switching projects in same window → new MCP connection → new bootstrap with new `workspace_root`.

---

## Multiple Workspaces

Cursor multi-root: Athena indexes primary root only unless `ATHENA_WORKSPACE_ROOT` configured in Rule.

Phase 4: `athena.yaml` multi-root list.

---

## Cloud Compatibility

| Aspect | Local Agent | Cloud Agent |
|--------|-------------|-------------|
| MCP config | `.cursor/mcp.json` / plugin | Team MCP at cursor.com/agents |
| User hooks | yes | no |
| `.athena/` | local disk | VM disk (ephemeral) |
| API keys | user env | team secrets |
| Git state | local branch | cloud branch |

**Cloud recommendation:** Register team HTTP Athena or ensure cloud VM has provider secrets. Memory persists for VM lifetime only unless external `ATHENA_DATA_DIR` mounted.

---

## Host Agnosticism (Future Frontends)

Core runtime (`athena/` package) has **zero imports** from `mcp_server/`. Alternative hosts:

| Host | Integration |
|------|-------------|
| CLI | `python -m athena.cli consult ...` calls `ConsultationEngine` directly |
| VS Code extension | Spawn MCP or embed Python |
| Claude Code | MCP stdio |
| OpenHands | MCP HTTP |

Only `mcp_server/` and `plugin/` are Cursor-specific.

---

## INSTRUCTIONS.md

Ship `plugin/INSTRUCTIONS.md` (Azure pattern) for MCP discovery:

- When to use `consult`
- Required `session_context` fields
- Tool naming: `Athena:consult`
- Troubleshooting: toggle server, new chat

---

## Pitfalls

- Hardcoding workspace paths in config — always use env interpolation.
- Assuming Composer passes rich context — enforce via Skill.
- Cloud ephemeral memory — document need for `athena_remember` + git-committed conventions.

---

## Versioning Contract

| Component | Version location |
|-----------|------------------|
| MCP tools | `schema_version` in responses |
| Plugin | `plugin.json` version |
| Spec | `docs/specs/README.md` |
| DB schema | `schema_migrations` table |

Breaking MCP input change → major plugin bump + migration notes.
