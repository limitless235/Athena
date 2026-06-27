"""Ollama local provider adapter."""

from __future__ import annotations

import os
import time
from collections.abc import AsyncIterator

import httpx
from athena.contracts.cancellation import CancellationToken
from athena.contracts.context import ProviderRequest, ProviderResponse, TokenUsage
from athena.contracts.planning import ModelRef
from athena.exceptions import ProviderUnavailableError
from athena.providers.provider_base import (
    HealthStatus,
    ProviderMetadata,
    StreamChunk,
    estimate_tokens_simple,
)


class OllamaProvider:
    provider_id = "ollama"

    def __init__(self, host: str | None = None) -> None:
        self._host = (host or os.environ.get("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")

    @property
    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            provider_id=self.provider_id,
            display_name="Ollama",
            requires_api_key=False,
            network_required=True,
            max_context_tokens=8192,
        )

    async def complete(
        self,
        request: ProviderRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> ProviderResponse:
        started = time.perf_counter()
        payload = {
            "model": request.model.api_model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "stream": False,
            "options": {"temperature": request.temperature, "num_predict": request.max_tokens},
        }
        timeout = request.timeout_ms / 1000
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(f"{self._host}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(f"Ollama request failed: {exc}") from exc
        content = data.get("message", {}).get("content", "")
        latency_ms = int((time.perf_counter() - started) * 1000)
        usage = TokenUsage(
            input_tokens=data.get("prompt_eval_count", 0),
            output_tokens=data.get("eval_count", 0),
            total_tokens=data.get("prompt_eval_count", 0) + data.get("eval_count", 0),
        )
        return ProviderResponse(
            request_id=request.request_id,
            content=content,
            finish_reason="stop",
            usage=usage,
            cost_usd=0.0,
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
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                response = await client.get(f"{self._host}/api/tags")
                response.raise_for_status()
        except httpx.HTTPError as exc:
            return HealthStatus(healthy=False, message=str(exc))
        latency_ms = int((time.perf_counter() - started) * 1000)
        return HealthStatus(healthy=True, latency_ms=latency_ms, message="reachable")

    def estimate_cost(self, usage: TokenUsage, model: ModelRef) -> float:
        return 0.0

    def estimate_tokens(self, text: str, model: ModelRef) -> int:
        return estimate_tokens_simple(text)
