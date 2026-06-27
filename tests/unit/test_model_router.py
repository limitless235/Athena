"""Model router tests."""

from __future__ import annotations

import pytest
from athena.capabilities.scoring import CapabilityScorer
from athena.config.loader import load_config
from athena.contracts.planning import CapabilityVector, ExecutionPlan, ModelRef
from athena.core.model_router import ModelRouter
from athena.exceptions import NoEligibleModelError
from athena.providers.registry import ProviderRegistry


@pytest.fixture
def router(tmp_path):
    config = load_config(tmp_path)
    return ModelRouter(config, CapabilityScorer(), ProviderRegistry(), config.mode_registry)


@pytest.mark.asyncio
async def test_routes_to_capability_match(router) -> None:
    vector = CapabilityVector(required={"architecture": 1.0}, advisor_type="architecture")
    plan = ExecutionPlan(mode="standard", max_cost_usd=1.0, max_latency_ms=60000)
    decision = await router.route(vector, plan)
    assert decision.selected_models
    assert decision.selected_models[0].model_id in {"claude-architecture", "gpt-architecture"}


@pytest.mark.asyncio
async def test_security_mode_filters_providers(router) -> None:
    vector = CapabilityVector(required={"security": 1.0}, advisor_type="security")
    plan = ExecutionPlan(
        mode="security",
        max_cost_usd=1.0,
        max_latency_ms=60000,
        provider_allowlist=["anthropic", "openai"],
    )
    decision = await router.route(vector, plan)
    assert all(model.provider_id in {"anthropic", "openai"} for model in decision.selected_models)


@pytest.mark.asyncio
async def test_local_first_prefers_ollama(router) -> None:
    vector = CapabilityVector(required={"fast_reasoning": 0.5}, advisor_type="architecture")
    plan = ExecutionPlan(
        mode="local_first",
        max_cost_usd=1.0,
        max_latency_ms=60000,
        fallback_chain=["ollama", "anthropic", "openai"],
    )
    decision = await router.route(vector, plan)
    assert decision.selected_models[0].provider_id == "ollama"


@pytest.mark.asyncio
async def test_budget_mode_prefers_lower_cost_model(router) -> None:
    vector = CapabilityVector(required={"fast_reasoning": 0.5}, advisor_type="architecture")
    plan = ExecutionPlan(mode="budget", max_cost_usd=0.05, max_latency_ms=60000)
    decision = await router.route(vector, plan)
    assert decision.selected_models[0].model_id == "ollama-local"


@pytest.mark.asyncio
async def test_no_eligible_model_raises(router) -> None:
    vector = CapabilityVector(required={"nonexistent_capability": 1.0}, advisor_type="architecture")
    plan = ExecutionPlan(mode="standard", max_cost_usd=1.0, max_latency_ms=60000)
    with pytest.raises(NoEligibleModelError):
        await router.route(vector, plan)


@pytest.mark.asyncio
async def test_failed_models_excluded_from_routing(router) -> None:
    vector = CapabilityVector(required={"architecture": 1.0}, advisor_type="architecture")
    plan = ExecutionPlan(mode="standard", max_cost_usd=1.0, max_latency_ms=60000)
    failed = [
        ModelRef(
            provider_id="anthropic",
            model_id="claude-architecture",
            api_model="claude-sonnet-4-20250514",
            capabilities=["architecture"],
        )
    ]
    decision = await router.route_with_fallback(vector, plan, failed)
    assert decision.selected_models[0].model_id != "claude-architecture"
