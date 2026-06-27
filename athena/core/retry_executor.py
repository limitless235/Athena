"""Retry execution for provider calls."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

from athena.contracts.cancellation import CancellationToken
from athena.exceptions import ProviderUnavailableError

T = TypeVar("T")


class RetryExecutor:
    async def execute_with_retry(
        self,
        func: Callable[..., Awaitable[T]],
        *args: object,
        max_attempts: int = 3,
        backoff_ms: list[int] | None = None,
        cancellation_token: CancellationToken | None = None,
        **kwargs: object,
    ) -> T:
        if cancellation_token is not None and cancellation_token.is_cancelled:
            raise ProviderUnavailableError("Consultation was cancelled")
        delays = backoff_ms or [200, 500, 1000]
        last_error: Exception | None = None
        for attempt in range(max_attempts):
            if cancellation_token is not None and cancellation_token.is_cancelled:
                raise ProviderUnavailableError("Consultation was cancelled")
            try:
                return await func(*args, **kwargs)
            except ProviderUnavailableError as exc:
                last_error = exc
                if attempt + 1 >= max_attempts:
                    break
                delay = delays[min(attempt, len(delays) - 1)] / 1000
                await asyncio.sleep(delay)
        if last_error:
            raise last_error
        raise ProviderUnavailableError("Provider call failed")
