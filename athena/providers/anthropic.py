"""Anthropic provider adapter."""

from __future__ import annotations

import os
import time
from collections.abc import AsyncIterator

from athena.contracts.cancellation import CancellationToken
from athena.contracts.context import Message, ProviderRequest, ProviderResponse, TokenUsage
from athena.contracts.planning import ModelRef
from athena.exceptions import ProviderAuthError, ProviderUnavailableError
from athena.providers.provider_base import (
    HealthStatus,
    ProviderMetadata,
    StreamChunk,
    estimate_tokens_simple,
)


class AnthropicProvider:
    provider_id = "anthropic"

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")

    @property
    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            provider_id=self.provider_id,
            display_name="Anthropic",
            supports_json_mode=True,
        )

    async def complete(
        self,
        request: ProviderRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> ProviderResponse:
        if not self._api_key:
            raise ProviderAuthError("ANTHROPIC_API_KEY is not configured")
        started = time.perf_counter()
        try:
            import anthropic
        except ImportError as exc:
            raise ProviderUnavailableError(
                "anthropic package not installed; pip install athena[providers]"
            ) from exc

        client = anthropic.AsyncAnthropic(api_key=self._api_key)
        system_prompt, messages = _split_messages(request.messages)
        response = await client.messages.create(
            model=request.model.api_model,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
            system=system_prompt or anthropic.NOT_GIVEN,
            messages=[{"role": m.role, "content": m.content} for m in messages if m.role != "system"],
        )
        content = "".join(
            block.text for block in response.content if getattr(block, "type", "") == "text"
        )
        usage = TokenUsage(
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            total_tokens=response.usage.input_tokens + response.usage.output_tokens,
        )
        latency_ms = int((time.perf_counter() - started) * 1000)
        cost = self.estimate_cost(usage, request.model)
        return ProviderResponse(
            request_id=request.request_id,
            content=content,
            finish_reason=response.stop_reason or "stop",
            usage=usage,
            cost_usd=cost,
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
            return HealthStatus(healthy=False, message="ANTHROPIC_API_KEY is not configured")
        return HealthStatus(healthy=True, latency_ms=0, message="configured")

    def estimate_cost(self, usage: TokenUsage, model: ModelRef) -> float:
        return (usage.input_tokens / 1_000_000 * 3.0) + (usage.output_tokens / 1_000_000 * 15.0)

    def estimate_tokens(self, text: str, model: ModelRef) -> int:
        return estimate_tokens_simple(text)


def _split_messages(messages: list[Message]) -> tuple[str, list[Message]]:
    system_parts = [message.content for message in messages if message.role == "system"]
    non_system = [message for message in messages if message.role != "system"]
    return "\n\n".join(system_parts), non_system
