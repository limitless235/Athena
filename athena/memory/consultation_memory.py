"""Consultation history queries."""

from __future__ import annotations

import json
from datetime import datetime

from athena.contracts.memory import HistoryEntry, HistoryFilter
from athena.contracts.results import ConsultationResult
from athena.memory.store import MemoryStore


class ConsultationMemory:
    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    async def record(self, entry: HistoryEntry) -> None:
        await self._store.execute(
            """
            INSERT INTO consultation_history
            (id, timestamp, advisor_type, question, session_context_hash, result_json, followed, outcome, git_commit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(entry.id),
                entry.timestamp.isoformat(),
                entry.advisor_type,
                entry.question,
                entry.session_context_hash,
                entry.result.model_dump_json(),
                None if entry.followed is None else int(entry.followed),
                entry.outcome,
                entry.git_commit,
            ),
        )

    async def query(self, filter: HistoryFilter) -> list[HistoryEntry]:
        if filter.consultation_id is not None:
            row = await self._store.fetchone(
                "SELECT * FROM consultation_history WHERE id = ?",
                (str(filter.consultation_id),),
            )
            if row is None:
                return []
            return [self._row_to_entry(row)]
        sql = "SELECT * FROM consultation_history WHERE 1=1"
        params: list[object] = []
        if filter.advisor_type:
            sql += " AND advisor_type = ?"
            params.append(filter.advisor_type)
        if filter.since:
            sql += " AND timestamp >= ?"
            params.append(filter.since.isoformat())
        sql += " ORDER BY timestamp DESC LIMIT ?"
        params.append(filter.limit)
        rows = await self._store.fetchall(sql, tuple(params))
        return [self._row_to_entry(row) for row in rows]

    async def summarize_for_context(self, advisor_type: str, limit: int = 3) -> str:
        entries = await self.query(HistoryFilter(advisor_type=advisor_type, limit=limit))
        if not entries:
            return ""
        lines = [f"- Q: {entry.question}\n  A: {entry.result.summary}" for entry in entries]
        return "Prior consultations:\n" + "\n".join(lines)

    @staticmethod
    def _row_to_entry(row: object) -> HistoryEntry:
        data = dict(row)  # type: ignore[arg-type]
        result = ConsultationResult.model_validate(json.loads(data["result_json"]))
        followed = data["followed"]
        return HistoryEntry(
            id=result.consultation_id,
            timestamp=datetime.fromisoformat(data["timestamp"]),
            advisor_type=data["advisor_type"],
            question=data["question"],
            session_context_hash=data["session_context_hash"],
            result=result,
            followed=None if followed is None else bool(followed),
            outcome=data["outcome"],
            git_commit=data["git_commit"],
        )
