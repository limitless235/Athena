"""Consultation cache tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from athena.contracts.results import ConsultationResult
from athena.core.cache import ConsultationCache
from athena.memory.store import MemoryStore


@pytest.fixture
async def cache(tmp_path):
    store = MemoryStore(tmp_path / "cache.db")
    await store.initialize()
    yield ConsultationCache(store)
    await store.close()


def _sample_result() -> ConsultationResult:
    return ConsultationResult(
        consultation_id=uuid4(),
        advisor_type="architecture",
        summary="Cached advice",
    )


@pytest.mark.asyncio
async def test_cache_miss_returns_none(cache) -> None:
    assert await cache.get("missing-key") is None


@pytest.mark.asyncio
async def test_cache_hit_returns_result(cache) -> None:
    result = _sample_result()
    await cache.set("key-1", result, ttl_seconds=3600)
    cached = await cache.get("key-1")
    assert cached is not None
    assert cached.summary == "Cached advice"
    assert cached.cached is True


@pytest.mark.asyncio
async def test_expired_entry_is_removed(cache) -> None:
    result = _sample_result()
    await cache.set("expired", result, ttl_seconds=1)
    expired_at = (datetime.now(tz=UTC) - timedelta(seconds=10)).isoformat()
    await cache._store.execute(
        "UPDATE consultation_cache SET expires_at = ? WHERE cache_key = ?",
        (expired_at, "expired"),
    )
    assert await cache.get("expired") is None


@pytest.mark.asyncio
async def test_cache_overwrite_updates_value(cache) -> None:
    first = _sample_result()
    second = first.model_copy(update={"summary": "Updated advice"})
    await cache.set("key", first, ttl_seconds=3600)
    await cache.set("key", second, ttl_seconds=3600)
    cached = await cache.get("key")
    assert cached is not None
    assert cached.summary == "Updated advice"


@pytest.mark.asyncio
async def test_invalidate_prefix_clears_cache(cache) -> None:
    await cache.set("key", _sample_result(), ttl_seconds=3600)
    await cache.invalidate_prefix("abc123")
    assert await cache.get("key") is None
