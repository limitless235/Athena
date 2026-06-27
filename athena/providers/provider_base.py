"""Provider protocol and shared utilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from athena.contracts.cancellation import CancellationToken
from athena.contracts.context import ProviderRequest, ProviderResponse, TokenUsage
from athena.contracts.planning import ModelRef


@dataclass(frozen=True)
class ProviderMetadata:
    provider_id: str
    display_name: str
    supports_streaming: bool = True
    supports_system_prompt: bool = True
    supports_json_mode: bool = False
    max_context_tokens: int = 128000
    default_timeout_ms: int = 60000
    requires_api_key: bool = True
    network_required: bool = True


@dataclass(frozen=True)
class HealthStatus:
    healthy: bool
    latency_ms: int = 0
    message: str | None = None


@dataclass
class StreamChunk:
    content: str
    finish_reason: str | None = None
    usage: TokenUsage | None = None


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
    ): ...

    async def health_check(self) -> HealthStatus: ...

    def estimate_cost(self, usage: TokenUsage, model: ModelRef) -> float: ...

    def estimate_tokens(self, text: str, model: ModelRef) -> int: ...


def estimate_tokens_simple(text: str) -> int:
    return max(1, len(text) // 4)
