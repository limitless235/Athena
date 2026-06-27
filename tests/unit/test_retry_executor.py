"""Retry executor tests."""

from __future__ import annotations

import pytest
from athena.contracts.cancellation import CancellationToken
from athena.core.retry_executor import RetryExecutor
from athena.exceptions import ProviderUnavailableError


@pytest.mark.asyncio
async def test_succeeds_on_first_attempt() -> None:
    executor = RetryExecutor()
    calls = {"count": 0}

    async def succeed() -> str:
        calls["count"] += 1
        return "ok"

    assert await executor.execute_with_retry(succeed, max_attempts=3) == "ok"
    assert calls["count"] == 1


@pytest.mark.asyncio
async def test_retries_transient_failures() -> None:
    executor = RetryExecutor()
    calls = {"count": 0}

    async def flaky() -> str:
        calls["count"] += 1
        if calls["count"] < 3:
            raise ProviderUnavailableError("temporary")
        return "ok"

    assert await executor.execute_with_retry(flaky, max_attempts=3, backoff_ms=[1, 1, 1]) == "ok"
    assert calls["count"] == 3


@pytest.mark.asyncio
async def test_cancellation_raises_before_call() -> None:
    executor = RetryExecutor()
    token = CancellationToken()
    token.cancel()

    async def never_called() -> str:
        raise AssertionError("should not run")

    with pytest.raises(ProviderUnavailableError, match="cancelled"):
        await executor.execute_with_retry(never_called, cancellation_token=token)
