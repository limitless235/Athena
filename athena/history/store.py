"""History store wrapper."""

from __future__ import annotations

from athena.contracts.memory import HistoryEntry, HistoryFilter
from athena.memory.consultation_memory import ConsultationMemory


class HistoryStore:
    def __init__(self, consultation_memory: ConsultationMemory) -> None:
        self._memory = consultation_memory

    async def append(self, entry: HistoryEntry) -> None:
        await self._memory.record(entry)

    async def get(self, consultation_id) -> HistoryEntry | None:
        entries = await self._memory.query(HistoryFilter(consultation_id=consultation_id, limit=1))
        return entries[0] if entries else None

    async def list(self, filter: HistoryFilter) -> list[HistoryEntry]:
        return await self._memory.query(filter)
