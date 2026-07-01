"""Background summarization of consultation history into project lore."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

from athena.contracts.memory import HistoryFilter
from athena.memory.consultation_memory import ConsultationMemory
from athena.memory.store import MemoryStore


class LoreSummarizer:
    def __init__(self, store: MemoryStore, consultation_memory: ConsultationMemory) -> None:
        self._store = store
        self._consultation_memory = consultation_memory

    async def summarize_recent(self, *, limit: int = 20) -> str | None:
        entries = await self._consultation_memory.query(HistoryFilter(limit=limit))
        if not entries:
            return None
        lines = [f"- {entry.advisor_type}: {entry.question} -> {entry.result.summary}" for entry in entries]
        summary = "Recent consultation themes:\n" + "\n".join(lines[:10])
        await self._store.execute(
            """
            INSERT INTO project_lore (id, summary, created_at)
            VALUES (?, ?, ?)
            """,
            (str(uuid4()), summary, datetime.now(tz=UTC).isoformat()),
        )
        return summary

    async def latest_lore(self) -> str | None:
        row = await self._store.fetchone(
            "SELECT summary FROM project_lore ORDER BY created_at DESC LIMIT 1"
        )
        return row["summary"] if row else None

    async def prune_old_lore(self, *, keep: int = 5) -> None:
        rows = await self._store.fetchall(
            "SELECT id FROM project_lore ORDER BY created_at DESC"
        )
        stale_ids = [row["id"] for row in rows[keep:]]
        for lore_id in stale_ids:
            await self._store.execute("DELETE FROM project_lore WHERE id = ?", (lore_id,))

    async def decisions_as_json(self) -> str:
        row = await self._store.fetchone("SELECT summary FROM project_lore ORDER BY created_at DESC LIMIT 1")
        return json.dumps({"latest_lore": row["summary"] if row else None})
