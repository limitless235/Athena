"""Provider adapter tests with mocks — no live API calls."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from athena.contracts.context import Message, ProviderRequest
from athena.contracts.planning import ModelRef
from athena.exceptions import ProviderAuthError, ProviderUnavailableError
from athena.providers.anthropic import AnthropicProvider
from athena.providers.ollama import OllamaProvider
from athena.providers.openai import OpenAIProvider
from athena.providers.provider_base import estimate_tokens_simple


def _request(provider_id: str, api_model: str) -> ProviderRequest:
    return ProviderRequest(
        model=ModelRef(
            provider_id=provider_id,
            model_id=f"{provider_id}-model",
            api_model=api_model,
            capabilities=["architecture"],
        ),
        messages=[Message(role="user", content="Hello")],
    )


@pytest.mark.asyncio
async def test_anthropic_auth_failure_without_api_key() -> None:
    provider = AnthropicProvider(api_key=None)
    with pytest.raises(ProviderAuthError):
        await provider.complete(_request("anthropic", "claude-sonnet-4-20250514"))


@pytest.mark.asyncio
async def test_openai_auth_failure_without_api_key() -> None:
    provider = OpenAIProvider(api_key=None)
    with pytest.raises(ProviderAuthError):
        await provider.complete(_request("openai", "gpt-4.1"))


@pytest.mark.asyncio
async def test_anthropic_complete_with_mocked_client() -> None:
    provider = AnthropicProvider(api_key="test-key")
    mock_response = MagicMock()
    mock_response.content = [MagicMock(type="text", text='{"summary":"ok"}')]
    mock_response.usage = MagicMock(input_tokens=1, output_tokens=2)
    mock_response.stop_reason = "end_turn"
    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(return_value=mock_response)
    with patch("anthropic.AsyncAnthropic", return_value=mock_client):
        response = await provider.complete(_request("anthropic", "claude-sonnet-4-20250514"))
    assert response.content == '{"summary":"ok"}'
    assert response.usage.total_tokens == 3


@pytest.mark.asyncio
async def test_openai_complete_with_mocked_client() -> None:
    provider = OpenAIProvider(api_key="test-key")
    mock_choice = MagicMock()
    mock_choice.message.content = "Advice"
    mock_choice.finish_reason = "stop"
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    mock_response.usage = MagicMock(prompt_tokens=3, completion_tokens=4, total_tokens=7)
    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
    with patch("openai.AsyncOpenAI", return_value=mock_client):
        response = await provider.complete(_request("openai", "gpt-4.1"))
    assert response.content == "Advice"


@pytest.mark.asyncio
async def test_ollama_unavailable_on_http_error() -> None:
    provider = OllamaProvider(host="http://localhost:59999")
    transport = httpx.MockTransport(lambda _request: httpx.Response(503))
    with (
        patch("httpx.AsyncClient", return_value=httpx.AsyncClient(transport=transport)),
        pytest.raises(ProviderUnavailableError),
    ):
        await provider.complete(_request("ollama", "llama3.2"))


@pytest.mark.asyncio
async def test_ollama_health_check_failure() -> None:
    provider = OllamaProvider(host="http://localhost:59999")
    with (
        patch("httpx.AsyncClient.get", side_effect=httpx.HTTPError("down")),
        patch(
            "httpx.AsyncClient.__aenter__",
            return_value=AsyncMock(get=AsyncMock(side_effect=httpx.HTTPError("down"))),
        ),
    ):
        status = await provider.health_check()
    assert status.healthy is False


def test_estimate_tokens_simple() -> None:
    assert estimate_tokens_simple("abcd") >= 1
