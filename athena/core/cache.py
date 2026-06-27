"""Consultation response cache."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from athena.contracts.results import ConsultationResult
from athena.memory.store import MemoryStore


class ConsultationCache:
    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    async def get(self, key: str) -> ConsultationResult | None:
        row = await self._store.fetchone(
            "SELECT result_json, expires_at FROM consultation_cache WHERE cache_key = ?",
            (key,),
        )
        if row is None:
            return None
        expires_at = datetime.fromisoformat(row["expires_at"])
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= datetime.now(tz=UTC):
            await self._store.execute("DELETE FROM consultation_cache WHERE cache_key = ?", (key,))
            return None
        payload = json.loads(row["result_json"])
        result = ConsultationResult.model_validate(payload)
        return result.model_copy(update={"cached": True})

    async def set(self, key: str, result: ConsultationResult, ttl_seconds: int) -> None:
        expires_at = datetime.now(tz=UTC) + timedelta(seconds=ttl_seconds)
        await self._store.execute(
            """
            INSERT INTO consultation_cache (cache_key, result_json, expires_at)
            VALUES (?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                result_json = excluded.result_json,
                expires_at = excluded.expires_at
            """,
            (key, result.model_dump_json(), expires_at.isoformat()),
        )

    async def invalidate_prefix(self, git_commit: str) -> int:
        await self._store.execute("DELETE FROM consultation_cache")
        return 0
