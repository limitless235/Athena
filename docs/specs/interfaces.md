# Document 2 — Interface Specification

All public interfaces use **async** methods unless noted. Thread safety: implementations must be safe for concurrent MCP tool calls (asyncio); SQLite uses `aiosqlite` with connection per task or WAL mode lock.

Types reference [data-contracts.md](./data-contracts.md).

---

## `ConsultationEngine`

**Module:** `athena/core/consultation_engine.py`

Orchestrates full consultation lifecycle.

```python
class ConsultationEngine:
    def __init__(
        self,
        capability_resolver: CapabilityResolver,
        strategy_engine: StrategyEngine,
        model_router: ModelRouter,
        context_builder: ContextBuilder,
        response_parser: ResponseParser,
        provider_registry: ProviderRegistry,
        project_memory: ProjectMemory,
        consultation_memory: ConsultationMemory,
        cache: ConsultationCache,
        history_store: HistoryStore,
        *,
        config: AthenaConfig,
    ) -> None: ...

    async def consult(
        self,
        request: ConsultationRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> ConsultationResult:
        """
        Full pipeline. Raises:
        - AdvisorNotFoundError
        - BudgetExceededError
        - ProviderUnavailableError
        - ConsultationTimeoutError
        - ContextBuildError
        Never raises for provider content errors; wraps in Result.warnings.
        """

    async def consult_stream(
        self,
        request: ConsultationRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> AsyncIterator[ConsultStreamEvent]:
        """
        Yields: status, token_delta, partial_section, final_result.
        Phase 2+; Phase 1 may raise NotImplementedError.
        """
```

**Thread safety:** One engine instance per MCP server process; stateless between calls except shared registries (read-only after init).

---

## `CapabilityResolver`

**Module:** `athena/core/capability_resolver.py`

```python
class CapabilityResolver:
    def __init__(
        self,
        profile_registry: AdvisorProfileRegistry,
        capability_registry: CapabilityRegistry,
    ) -> None: ...

    def resolve(
        self,
        advisor_type: str,
        question: str,
        *,
        session_context: SessionContext | None = None,
    ) -> CapabilityVector:
        """Raises AdvisorNotFoundError."""

    def suggest_advisor_type(
        self,
        question: str,
        chosen: str,
    ) -> str | None:
        """Keyword heuristic; non-blocking hint."""
```

**Async:** No. Pure CPU.

---

## `StrategyEngine`

**Module:** `athena/core/strategy_engine.py`

```python
class StrategyEngine:
    def __init__(
        self,
        mode_registry: ModeRegistry,
        cache: ConsultationCache,
        config: AthenaConfig,
    ) -> None: ...

    async def plan(
        self,
        capability_vector: CapabilityVector,
        request: ConsultationRequest,
        *,
        memory_freshness: MemoryFreshness | None = None,
    ) -> ExecutionPlan:
        """
        Checks cache if use_cache. Raises BudgetExceededError
        if constraints impossible.
        """
```

See [strategy-engine.md](./strategy-engine.md).

---

## `ModelRouter`

**Module:** `athena/core/model_router.py`

```python
class ModelRouter:
    def __init__(
        self,
        model_registry: ModelRegistry,
        capability_scorer: CapabilityScorer,
        provider_registry: ProviderRegistry,
    ) -> None: ...

    async def route(
        self,
        capability_vector: CapabilityVector,
        execution_plan: ExecutionPlan,
    ) -> RoutingDecision:
        """
        Raises NoEligibleModelError if no model matches.
        Filters by provider health if check_health=True.
        """

    async def route_with_fallback(
        self,
        capability_vector: CapabilityVector,
        execution_plan: ExecutionPlan,
        failed_models: list[ModelRef],
    ) -> RoutingDecision:
        """Excludes failed_models; uses fallback_chain."""
```

**Async:** Health checks are async.

---

## `ContextBuilder`

**Module:** `athena/core/context_builder.py`

```python
class ContextBuilder:
    def __init__(
        self,
        project_memory: ProjectMemory,
        prompt_composer: PromptComposer,
        token_budget: TokenBudgetManager,
        workspace_root: Path,
    ) -> None: ...

    async def build(
        self,
        request: ConsultationRequest,
        advisor_profile: AdvisorProfile,
        *,
        skip_memory: bool = False,
    ) -> ConsultationContext:
        """Raises ContextBuildError on missing workspace/files."""

    async def enrich_files(
        self,
        paths: list[str],
        budget_tokens: int,
    ) -> list[ContextSection]:
        """Targeted file read + truncate."""
```

---

## `ResponseParser`

**Module:** `athena/core/response_parser.py`

```python
class ResponseParser:
    def parse(
        self,
        raw_content: str,
        *,
        advisor_profile: AdvisorProfile,
        provider_response: ProviderResponse,
    ) -> ParsedAdvice:
        """Structured extraction; falls back to markdown sections."""

    def merge_consensus(
        self,
        responses: list[ParsedAdvice],
    ) -> ParsedAdvice:
        """Phase 5 consensus mode."""
```

---

## `ProjectMemory`

**Module:** `athena/memory/project_memory.py`

```python
class ProjectMemory:
    def __init__(
        self,
        store: MemoryStore,
        indexer: Indexer,
        graph: RepositoryGraph,
        workspace_root: Path,
    ) -> None: ...

    async def ensure_fresh(
        self,
        *,
        max_commits_behind: int = 5,
    ) -> MemoryFreshness:
        """Incremental index if stale."""

    async def snapshot(
        self,
        *,
        relevant_files: list[str] | None = None,
        query: str | None = None,
    ) -> ProjectMemorySnapshot: ...

    async def remember_decision(
        self,
        decision: DesignDecisionInput,
    ) -> DesignDecision:

    async def status(self) -> IndexStatus:
```

---

## `Indexer`

**Module:** `athena/memory/indexer.py`

```python
class Indexer:
    async def full_index(self) -> IndexResult: ...
    async def incremental_index(
        self,
        since_commit: str | None = None,
    ) -> IndexResult: ...
    async def index_files(self, paths: list[str]) -> IndexResult: ...
```

**Cancellation:** Respects `CancellationToken`; partial index marked in `IndexStatus`.

---

## `RepositoryGraph`

**Module:** `athena/memory/repository_graph.py`

```python
class RepositoryGraph:
    async def get_module_neighbors(
        self, module_id: str, depth: int = 1
    ) -> GraphSlice: ...

    async def find_module_for_file(self, path: str) -> str | None: ...

    async def detect_layer_violations(
        self, rules: list[LayerRule]
    ) -> list[Violation]:
        """Phase 5."""
```

---

## `ConsultationMemory`

**Module:** `athena/memory/consultation_memory.py`

```python
class ConsultationMemory:
    async def record(self, entry: HistoryEntry) -> None: ...
    async def query(
        self,
        *,
        advisor_type: str | None = None,
        limit: int = 20,
        since: datetime | None = None,
    ) -> list[HistoryEntry]: ...

    async def summarize_for_context(
        self,
        advisor_type: str,
        limit: int = 3,
    ) -> str:
        """Compressed prior consultations for context builder."""
```

---

## `ConsultationCache`

**Module:** `athena/core/cache.py`

```python
class ConsultationCache:
    async def get(self, key: CacheKey) -> ConsultationResult | None: ...
    async def set(
        self, key: CacheKey, result: ConsultationResult, ttl_seconds: int
    ) -> None: ...
    async def invalidate_prefix(self, git_commit: str) -> int: ...
```

---

## `TokenBudgetManager`

**Module:** `athena/core/token_budget.py`

```python
class TokenBudgetManager:
    def __init__(self, max_tokens: int, encoder
        : TokenCounter) -> None: ...

    def allocate(
        self,
        sections: list[ContextSection],
        priorities: dict[str, int],
    ) -> list[ContextSection]:
        """Returns sections trimmed to budget."""

    def estimate(self, text: str) -> int: ...
```

---

## `Provider` (Protocol)

**Module:** `athena/providers/provider_base.py`

```python
class Provider(Protocol):
    @property
    def provider_id(self) -> str: ...

    @property
    def metadata(self) -> ProviderMetadata: ...

    async def complete(
        self,
        request: ProviderRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> ProviderResponse: ...

    async def complete_stream(
        self,
        request: ProviderRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> AsyncIterator[StreamChunk]: ...

    async def health_check(self) -> HealthStatus: ...

    def estimate_cost(self, usage: TokenUsage, model: ModelRef) -> float: ...

    def estimate_tokens(self, text: str, model: ModelRef) -> int: ...
```

See [provider-sdk.md](./provider-sdk.md).

---

## `ProviderRegistry`

**Module:** `athena/providers/registry.py`

```python
class ProviderRegistry:
    def get(self, provider_id: str) -> Provider: ...
    def list_providers(self) -> list[ProviderMetadata]: ...
    def list_available(self) -> list[str]:
        """Sync; cached health from last check."""
```

---

## `AdvisorProfileRegistry`

**Module:** `athena/capabilities/profiles.py`

```python
class AdvisorProfileRegistry:
    def get(self, advisor_type: str) -> AdvisorProfile: ...
    def list_profiles(self) -> list[AdvisorProfile]: ...
    def validate(self) -> list[ValidationError]:
        """Startup validation of composition."""
    def reload(self) -> None:
        """Dev/test hot reload."""
```

---

## `PromptComposer`

**Module:** `athena/prompts/composer.py`

```python
class PromptComposer:
    def compose_system(
        self,
        advisor_profile: AdvisorProfile,
        *,
        org_id: str | None = None,
        project_overrides: Path | None = None,
    ) -> str: ...

    def compose_user_packet(
        self,
        request: ConsultationRequest,
        memory_snapshot: ProjectMemorySnapshot,
        sections: list[ContextSection],
    ) -> str: ...
```

See [prompt-framework.md](./prompt-framework.md).

---

## `HistoryStore`

**Module:** `athena/history/store.py`

```python
class HistoryStore:
    async def append(self, entry: HistoryEntry) -> None: ...
    async def get(self, consultation_id: UUID) -> HistoryEntry | None: ...
    async def list(
        self, filter: HistoryFilter
    ) -> list[HistoryEntry]: ...
```

---

## `MemoryStore`

**Module:** `athena/memory/store.py`

SQLite abstraction. See [project-memory.md](./project-memory.md).

```python
class MemoryStore:
    async def initialize(self) -> None: ...
    async def migrate(self) -> None: ...
    async def transaction(self) -> AsyncContextManager[Connection]: ...
```

---

## `CancellationToken`

**Module:** `athena/contracts/cancellation.py`

```python
class CancellationToken:
    def cancel(self) -> None: ...
    @property
    def is_cancelled(self) -> bool: ...
    async def wait_until_cancelled(self) -> None: ...
```

Propagate on MCP client disconnect (Phase 2+).

---

## Exception Hierarchy

**Module:** `athena/exceptions.py`

```python
class AthenaError(Exception): ...
class AdvisorNotFoundError(AthenaError): ...
class BudgetExceededError(AthenaError): ...
class ProviderUnavailableError(AthenaError): ...
class ProviderAuthError(AthenaError): ...
class ConsultationTimeoutError(AthenaError): ...
class ContextBuildError(AthenaError): ...
class NoEligibleModelError(AthenaError): ...
class IndexError(AthenaError): ...
class ConfigurationError(AthenaError): ...
```

All implement `to_dict() -> dict` for MCP errors.

---

## Factory Entry Point

**Module:** `athena/bootstrap.py`

```python
async def create_athena_runtime(
    workspace_root: Path,
    config_paths: list[Path] | None = None,
) -> AthenaRuntime:
    """Wires all dependencies; called from mcp_server/server.py startup."""

class AthenaRuntime:
    engine: ConsultationEngine
    project_memory: ProjectMemory
    profile_registry: AdvisorProfileRegistry
    async def shutdown(self) -> None: ...
```

**Lifecycle:** One `AthenaRuntime` per MCP server process; recreated on workspace change.
