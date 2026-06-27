"""Strategy engine tests."""

from __future__ import annotations

import pytest
from athena.config.loader import load_config
from athena.contracts.planning import CapabilityVector
from athena.contracts.requests import ConsultationRequest, ConsultConstraints
from athena.core.cache import ConsultationCache
from athena.core.strategy_engine import StrategyEngine
from athena.memory.store import MemoryStore


@pytest.fixture
async def strategy_engine(tmp_path):
    config = load_config(tmp_path)
    store = MemoryStore(tmp_path / ".athena" / "memory.db")
    await store.initialize()
    engine = StrategyEngine(config.mode_registry, ConsultationCache(store), config)
    yield engine
    await store.close()


@pytest.mark.parametrize(
    "mode,skip_memory,use_cache",
    [
        ("standard", False, True),
        ("fast", True, True),
        ("premium", False, False),
        ("budget", False, True),
        ("security", False, True),
        ("local_first", False, True),
    ],
)
@pytest.mark.asyncio
async def test_mode_templates(strategy_engine, mode, skip_memory, use_cache) -> None:
    vector = CapabilityVector(required={"architecture": 0.8}, advisor_type="architecture")
    request = ConsultationRequest(advisor_type="architecture", question="Mode test?", mode=mode)
    plan = await strategy_engine.plan(vector, request)
    assert plan.mode == mode
    assert plan.skip_memory_enrichment is skip_memory
    assert plan.use_cache is use_cache


@pytest.mark.asyncio
async def test_require_local_constraint_forces_ollama(strategy_engine) -> None:
    vector = CapabilityVector(required={"architecture": 0.8}, advisor_type="architecture")
    request = ConsultationRequest(
        advisor_type="architecture",
        question="Local only?",
        constraints=ConsultConstraints(require_local=True),
    )
    plan = await strategy_engine.plan(vector, request)
    assert plan.provider_allowlist == ["ollama"]


@pytest.mark.asyncio
async def test_local_first_includes_ollama_in_fallback(strategy_engine) -> None:
    vector = CapabilityVector(required={"architecture": 0.8}, advisor_type="architecture")
    request = ConsultationRequest(advisor_type="architecture", question="Local first?", mode="local_first")
    plan = await strategy_engine.plan(vector, request)
    assert "ollama" in plan.fallback_chain


@pytest.mark.asyncio
async def test_cache_key_changes_with_git_commit(strategy_engine) -> None:
    request = ConsultationRequest(advisor_type="architecture", question="Same question")
    key_a = strategy_engine.cache_key(request, "abc123")
    key_b = strategy_engine.cache_key(request, "def456")
    assert key_a != key_b


@pytest.mark.asyncio
async def test_cache_key_stable_for_same_input(strategy_engine) -> None:
    request = ConsultationRequest(advisor_type="architecture", question="Same question")
    assert strategy_engine.cache_key(request, "abc123") == strategy_engine.cache_key(request, "abc123")
