"""Consultation strategy planning."""

from __future__ import annotations

import hashlib
import json

from athena.config.loader import AthenaConfig, ModeRegistry
from athena.contracts.base import MemoryFreshness
from athena.contracts.planning import CapabilityVector, ExecutionPlan, RetryPolicy
from athena.contracts.requests import ConsultationRequest
from athena.core.cache import ConsultationCache


class StrategyEngine:
    def __init__(
        self,
        mode_registry: ModeRegistry,
        cache: ConsultationCache,
        config: AthenaConfig,
    ) -> None:
        self._modes = mode_registry
        self._cache = cache
        self._config = config

    async def plan(
        self,
        capability_vector: CapabilityVector,
        request: ConsultationRequest,
        *,
        memory_freshness: MemoryFreshness | None = None,
    ) -> ExecutionPlan:
        profile_mode = request.mode
        mode_entry = self._modes.get(profile_mode)
        constraints = request.constraints
        max_cost = constraints.max_cost_usd or mode_entry.max_cost_usd
        max_latency = constraints.max_latency_ms or mode_entry.max_latency_ms
        provider_allowlist = constraints.provider_allowlist or mode_entry.provider_allowlist
        if constraints.require_local:
            provider_allowlist = ["ollama"]
        fallback_chain = list(mode_entry.fallback_chain)
        if mode_entry.require_local_attempt and "ollama" not in fallback_chain:
            fallback_chain.insert(0, "ollama")
        return ExecutionPlan(
            mode=profile_mode,
            num_advisors=mode_entry.num_advisors,
            max_cost_usd=max_cost,
            max_latency_ms=max_latency,
            provider_allowlist=provider_allowlist,
            fallback_chain=fallback_chain,
            retry_policy=RetryPolicy(),
            use_cache=mode_entry.use_cache and not constraints.privacy_redact,
            cache_ttl_seconds=mode_entry.cache_ttl_seconds,
            skip_memory_enrichment=mode_entry.skip_memory_enrichment,
            parallel_execution=mode_entry.parallel_execution,
            min_distinct_providers=mode_entry.min_distinct_providers,
        )

    def cache_key(self, request: ConsultationRequest, git_commit: str | None) -> str:
        normalized_question = " ".join(request.question.lower().split())
        session_payload = request.session_context.model_dump(mode="json")
        session_hash = hashlib.sha256(
            json.dumps(session_payload, sort_keys=True).encode("utf-8")
        ).hexdigest()
        raw = "|".join(
            [
                request.advisor_type,
                normalized_question,
                session_hash,
                git_commit or "no-git",
                request.mode,
            ]
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
