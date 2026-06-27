"""OpenAI provider adapter."""

from __future__ import annotations

import os
import time
from collections.abc import AsyncIterator

from athena.contracts.cancellation import CancellationToken
from athena.contracts.context import ProviderRequest, ProviderResponse, TokenUsage
from athena.contracts.planning import ModelRef
from athena.exceptions import ProviderAuthError, ProviderUnavailableError
from athena.providers.provider_base import (
    HealthStatus,
    ProviderMetadata,
    StreamChunk,
    estimate_tokens_simple,
)


class OpenAIProvider:
    provider_id = "openai"

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key or os.environ.get("OPENAI_API_KEY")

    @property
    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            provider_id=self.provider_id,
            display_name="OpenAI",
            supports_json_mode=True,
        )

    async def complete(
        self,
        request: ProviderRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> ProviderResponse:
        if not self._api_key:
            raise ProviderAuthError("OPENAI_API_KEY is not configured")
        started = time.perf_counter()
        try:
            from openai import AsyncOpenAI
        except ImportError as exc:
            raise ProviderUnavailableError(
                "openai package not installed; pip install athena[providers]"
            ) from exc

        client = AsyncOpenAI(api_key=self._api_key)
        response = await client.chat.completions.create(
            model=request.model.api_model,
            messages=[{"role": m.role, "content": m.content} for m in request.messages],
            max_tokens=request.max_tokens,
            temperature=request.temperature,
        )
        choice = response.choices[0]
        usage_raw = response.usage
        usage = TokenUsage(
            input_tokens=usage_raw.prompt_tokens if usage_raw else 0,
            output_tokens=usage_raw.completion_tokens if usage_raw else 0,
            total_tokens=usage_raw.total_tokens if usage_raw else 0,
        )
        latency_ms = int((time.perf_counter() - started) * 1000)
        return ProviderResponse(
            request_id=request.request_id,
            content=choice.message.content or "",
            finish_reason=choice.finish_reason or "stop",
            usage=usage,
            cost_usd=self.estimate_cost(usage, request.model),
            latency_ms=latency_ms,
        )

    async def complete_stream(
        self,
        request: ProviderRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> AsyncIterator[StreamChunk]:
        response = await self.complete(request, cancellation_token=cancellation_token)
        yield StreamChunk(content=response.content, finish_reason=response.finish_reason, usage=response.usage)

    async def health_check(self) -> HealthStatus:
        if not self._api_key:
            return HealthStatus(healthy=False, message="OPENAI_API_KEY is not configured")
        return HealthStatus(healthy=True, latency_ms=0, message="configured")

    def estimate_cost(self, usage: TokenUsage, model: ModelRef) -> float:
        return (usage.input_tokens / 1_000_000 * 2.0) + (usage.output_tokens / 1_000_000 * 8.0)

    def estimate_tokens(self, text: str, model: ModelRef) -> int:
        return estimate_tokens_simple(text)
