"""Mock provider implementations for deterministic tests."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from athena.contracts.cancellation import CancellationToken
from athena.contracts.context import ProviderRequest, ProviderResponse, TokenUsage
from athena.contracts.planning import ModelRef
from athena.exceptions import ProviderAuthError, ProviderUnavailableError
from athena.providers.provider_base import HealthStatus, ProviderMetadata, StreamChunk


@dataclass
class MockProvider:
    provider_id: str = "anthropic"
    content: str = (
        '{"summary":"Mock advice","reasoning":"Because tests","recommendations":["Do the thing"],'
        '"risks":["None"],"confidence":0.9,"next_steps":["Ship it"]}'
    )
    healthy: bool = True
    fail_count: int = 0
    fail_with: type[Exception] | None = None
    calls: list[ProviderRequest] = field(default_factory=list)

    @property
    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            provider_id=self.provider_id,
            display_name=f"Mock {self.provider_id}",
            supports_json_mode=True,
        )

    async def complete(
        self,
        request: ProviderRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> ProviderResponse:
        self.calls.append(request)
        if cancellation_token is not None and cancellation_token.is_cancelled:
            raise ProviderUnavailableError("Cancelled")
        if self.fail_with is not None and self.fail_count > 0:
            self.fail_count -= 1
            raise self.fail_with("Simulated provider failure")
        if self.fail_count > 0:
            self.fail_count -= 1
            raise ProviderUnavailableError("Simulated transient failure")
        return ProviderResponse(
            request_id=request.request_id,
            content=self.content,
            usage=TokenUsage(input_tokens=10, output_tokens=20, total_tokens=30),
            cost_usd=0.01,
            latency_ms=1,
        )

    async def complete_stream(
        self,
        request: ProviderRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> AsyncIterator[StreamChunk]:
        response = await self.complete(request, cancellation_token=cancellation_token)
        yield StreamChunk(content=response.content, finish_reason="stop", usage=response.usage)

    async def health_check(self) -> HealthStatus:
        if not self.healthy:
            return HealthStatus(healthy=False, message="unhealthy")
        return HealthStatus(healthy=True, latency_ms=1)

    def estimate_cost(self, usage: TokenUsage, model: ModelRef) -> float:
        return 0.01

    def estimate_tokens(self, text: str, model: ModelRef) -> int:
        return max(1, len(text) // 4)


@dataclass
class AuthFailureProvider(MockProvider):
    provider_id: str = "anthropic"

    async def complete(
        self,
        request: ProviderRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> ProviderResponse:
        raise ProviderAuthError("Invalid API key")
