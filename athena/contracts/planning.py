"""Planning and routing contracts."""

from __future__ import annotations

from pydantic import Field

from athena.contracts.base import ConsultationMode, FrozenModel


class RetryPolicy(FrozenModel):
    max_attempts: int = 3
    backoff_ms: list[int] = Field(default_factory=lambda: [500, 2000, 8000])
    retry_on: list[str] = Field(
        default_factory=lambda: ["rate_limit", "timeout", "server_error"]
    )
    fail_fast_on: list[str] = Field(
        default_factory=lambda: ["auth_error", "invalid_request"]
    )


class ModelRef(FrozenModel):
    provider_id: str
    model_id: str
    api_model: str
    capabilities: list[str] = Field(default_factory=list)


class CapabilityVector(FrozenModel):
    required: dict[str, float] = Field(default_factory=dict)
    optional: dict[str, float] = Field(default_factory=dict)
    advisor_type: str
    resolved_profiles: list[str] = Field(default_factory=list)


class ExecutionPlan(FrozenModel):
    mode: ConsultationMode
    num_advisors: int = 1
    max_cost_usd: float
    max_latency_ms: int
    provider_allowlist: list[str] | None = None
    fallback_chain: list[str] = Field(default_factory=list)
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    use_cache: bool = True
    cache_ttl_seconds: int = 3600
    skip_memory_enrichment: bool = False
    parallel_execution: bool = False
    min_distinct_providers: int = 1


class RoutingDecision(FrozenModel):
    selected_models: list[ModelRef]
    estimated_cost_usd: float
    estimated_latency_ms: int
    rationale: str
    fallback_models: list[ModelRef] = Field(default_factory=list)


class ExecutionMetadata(FrozenModel):
    mode: ConsultationMode
    models_used: list[ModelRef] = Field(default_factory=list)
    total_cost_usd: float = 0.0
    total_latency_ms: int = 0
    cache_hit: bool = False
