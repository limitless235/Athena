"""Model selection based on capabilities and strategy."""

from __future__ import annotations

from athena.capabilities.scoring import CapabilityScorer
from athena.config.loader import AthenaConfig, ModeRegistry
from athena.contracts.planning import CapabilityVector, ExecutionPlan, ModelRef, RoutingDecision
from athena.exceptions import NoEligibleModelError
from athena.providers.registry import ProviderRegistry


class ModelRouter:
    def __init__(
        self,
        config: AthenaConfig,
        scorer: CapabilityScorer,
        provider_registry: ProviderRegistry,
        mode_registry: ModeRegistry,
    ) -> None:
        self._config = config
        self._scorer = scorer
        self._providers = provider_registry
        self._modes = mode_registry

    async def route(
        self,
        capability_vector: CapabilityVector,
        execution_plan: ExecutionPlan,
    ) -> RoutingDecision:
        return await self.route_with_fallback(capability_vector, execution_plan, [])

    async def route_with_fallback(
        self,
        capability_vector: CapabilityVector,
        execution_plan: ExecutionPlan,
        failed_models: list[ModelRef],
    ) -> RoutingDecision:
        mode_entry = self._modes.get(execution_plan.mode)
        allowed = (
            set(execution_plan.provider_allowlist)
            if execution_plan.provider_allowlist
            else None
        )
        denied = set()
        failed_ids = {model.model_id for model in failed_models}
        ranked = self._scorer.rank_models(
            self._config.model_registry,
            capability_vector,
            allowed_providers=allowed,
            denied_providers=denied,
            optimize_for=mode_entry.optimize_for,
        )
        ranked = [item for item in ranked if item[0] not in failed_ids]
        if execution_plan.fallback_chain:
            ranked.sort(
                key=lambda item: (
                    execution_plan.fallback_chain.index(item[1].provider_id)
                    if item[1].provider_id in execution_plan.fallback_chain
                    else len(execution_plan.fallback_chain),
                    -item[2],
                )
            )
        if not ranked:
            raise NoEligibleModelError("No eligible model found for requested capabilities")
        selected: list[ModelRef] = []
        providers_seen: set[str] = set()
        for _model_id, model_ref, _score, _entry in ranked:
            if execution_plan.parallel_execution and len(selected) >= execution_plan.num_advisors:
                break
            if (
                execution_plan.min_distinct_providers > 1
                and model_ref.provider_id in providers_seen
                and len(providers_seen) < execution_plan.min_distinct_providers
            ):
                continue
            selected.append(model_ref)
            providers_seen.add(model_ref.provider_id)
            if not execution_plan.parallel_execution:
                break
        if not selected:
            raise NoEligibleModelError("Unable to satisfy provider diversity constraints")
        top_score = ranked[0][2]
        entry = ranked[0][3]
        estimated_cost = (entry.pricing.input_per_1m + entry.pricing.output_per_1m) / 1_000_000
        return RoutingDecision(
            selected_models=selected,
            estimated_cost_usd=min(estimated_cost, execution_plan.max_cost_usd),
            estimated_latency_ms=min(execution_plan.max_latency_ms, 60000),
            rationale=f"Selected {selected[0].model_id} with capability score {top_score:.2f}",
            fallback_models=[item[1] for item in ranked[1:4]],
        )
