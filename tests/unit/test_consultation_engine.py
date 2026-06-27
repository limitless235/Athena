"""Consultation engine orchestration tests."""

from __future__ import annotations

import pytest
from athena.contracts.requests import ConsultationRequest, SessionContext
from athena.exceptions import ProviderAuthError, ProviderUnavailableError
from tests.helpers.mock_provider import AuthFailureProvider, MockProvider


@pytest.mark.asyncio
async def test_successful_consultation(runtime_with_mock) -> None:
    runtime, mock = runtime_with_mock
    result = await runtime.engine.consult(
        ConsultationRequest(
            advisor_type="architecture",
            question="Should we split the auth module?",
            session_context=SessionContext(goal="Refactor auth"),
        )
    )
    assert result.summary == "Mock advice"
    assert result.recommendations == ["Do the thing"]
    assert result.execution is not None
    assert len(mock.calls) == 1


@pytest.mark.asyncio
async def test_retry_succeeds_after_transient_failure(runtime_with_mock) -> None:
    runtime, mock = runtime_with_mock
    mock.fail_count = 2
    result = await runtime.engine.consult(
        ConsultationRequest(advisor_type="architecture", question="Retry test?")
    )
    assert result.summary
    assert len(mock.calls) == 3


@pytest.mark.asyncio
async def test_provider_failure_raises_after_retries_exhausted(runtime_with_mock) -> None:
    runtime, mock = runtime_with_mock
    mock.fail_count = 10
    runtime.provider_registry.register(MockProvider(provider_id="openai", fail_count=10))
    runtime.provider_registry.register(MockProvider(provider_id="ollama", fail_count=10))
    with pytest.raises(ProviderUnavailableError):
        await runtime.engine.consult(
            ConsultationRequest(advisor_type="architecture", question="Will this fail?")
        )


@pytest.mark.asyncio
async def test_cache_hit_skips_provider_call(runtime_with_mock) -> None:
    runtime, mock = runtime_with_mock
    request = ConsultationRequest(advisor_type="architecture", question="Cache me?")
    first = await runtime.engine.consult(request)
    second = await runtime.engine.consult(request)
    assert first.cached is False
    assert second.cached is True
    assert len(mock.calls) == 1


@pytest.mark.asyncio
async def test_malformed_provider_response_uses_fallback_parser(runtime_with_mock) -> None:
    runtime, mock = runtime_with_mock
    mock.content = "## Summary\nFallback summary\n\n## Recommendations\n- One"
    result = await runtime.engine.consult(
        ConsultationRequest(advisor_type="architecture", question="Parse markdown?")
    )
    assert "Fallback summary" in result.summary
    assert result.recommendations == ["One"]


@pytest.mark.asyncio
async def test_missing_goal_adds_warning(runtime_with_mock) -> None:
    runtime, _mock = runtime_with_mock
    result = await runtime.engine.consult(
        ConsultationRequest(advisor_type="architecture", question="No goal provided")
    )
    assert any("goal" in warning.lower() for warning in result.warnings)


@pytest.mark.asyncio
async def test_fast_mode_skips_memory_enrichment(runtime_with_mock) -> None:
    runtime, _mock = runtime_with_mock
    await runtime.project_memory.index(mode="full")
    result = await runtime.engine.consult(
        ConsultationRequest(
            advisor_type="architecture",
            question="Fast path?",
            mode="fast",
        )
    )
    assert result.execution is not None
    assert result.execution.mode == "fast"


@pytest.mark.asyncio
async def test_auth_failure_surfaces_without_retry(runtime) -> None:
    runtime.provider_registry.register(AuthFailureProvider())
    with pytest.raises(ProviderAuthError):
        await runtime.engine.consult(
            ConsultationRequest(advisor_type="architecture", question="Auth fail?")
        )
