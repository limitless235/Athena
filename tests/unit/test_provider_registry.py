"""Provider registry tests."""

from __future__ import annotations

import pytest
from athena.exceptions import ProviderUnavailableError
from athena.providers.registry import ProviderRegistry
from tests.helpers.mock_provider import MockProvider


@pytest.mark.asyncio
async def test_register_and_lookup_provider() -> None:
    registry = ProviderRegistry()
    provider = MockProvider(provider_id="openai")
    registry.register(provider)
    assert registry.get("openai") is provider


@pytest.mark.asyncio
async def test_duplicate_registration_overwrites() -> None:
    registry = ProviderRegistry()
    first = MockProvider(provider_id="anthropic", content="first")
    second = MockProvider(provider_id="anthropic", content="second")
    registry.register(first)
    registry.register(second)
    assert registry.get("anthropic").content == "second"


@pytest.mark.asyncio
async def test_unknown_provider_raises() -> None:
    registry = ProviderRegistry()
    with pytest.raises(ProviderUnavailableError):
        registry.get("missing")


@pytest.mark.asyncio
async def test_list_providers_returns_metadata() -> None:
    registry = ProviderRegistry({"anthropic": MockProvider()})
    metadata = registry.list_providers()
    assert len(metadata) == 1
    assert metadata[0].provider_id == "anthropic"


@pytest.mark.asyncio
async def test_health_status_reports_all_providers() -> None:
    registry = ProviderRegistry()
    registry.register(MockProvider(provider_id="anthropic", healthy=True))
    registry.register(MockProvider(provider_id="openai", healthy=False))
    statuses = await registry.health_status()
    assert len(statuses) == 2
    by_id = dict(statuses)
    assert by_id["anthropic"].healthy is True
    assert by_id["openai"].healthy is False
