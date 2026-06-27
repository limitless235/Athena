"""Provider instance registry."""

from __future__ import annotations

from athena.exceptions import ProviderUnavailableError
from athena.providers.provider_base import HealthStatus, Provider, ProviderMetadata


class ProviderRegistry:
    def __init__(self, providers: dict[str, Provider] | None = None) -> None:
        self._providers: dict[str, Provider] = providers or {}

    def register(self, provider: Provider) -> None:
        self._providers[provider.provider_id] = provider

    def get(self, provider_id: str) -> Provider:
        provider = self._providers.get(provider_id)
        if provider is None:
            raise ProviderUnavailableError(f"Unknown provider: {provider_id}")
        return provider

    def list_providers(self) -> list[ProviderMetadata]:
        return [provider.metadata for provider in self._providers.values()]

    async def list_available(self) -> list[str]:
        available: list[str] = []
        for provider_id, provider in self._providers.items():
            status = await provider.health_check()
            if status.healthy:
                available.append(provider_id)
        return available

    async def health_status(self) -> list[tuple[str, HealthStatus]]:
        results: list[tuple[str, HealthStatus]] = []
        for provider_id, provider in self._providers.items():
            results.append((provider_id, await provider.health_check()))
        return results
