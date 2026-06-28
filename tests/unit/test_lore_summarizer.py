"""Lore summarizer tests."""

from __future__ import annotations

import pytest
from athena.memory.consultation_memory import ConsultationMemory
from athena.memory.lore_summarizer import LoreSummarizer
from athena.memory.store import MemoryStore


@pytest.fixture
async def lore(tmp_path):
    store = MemoryStore(tmp_path / "lore.db")
    await store.initialize()
    consultation_memory = ConsultationMemory(store)
    summarizer = LoreSummarizer(store, consultation_memory)
    yield summarizer, store
    await store.close()


@pytest.mark.asyncio
async def test_summarize_recent_returns_none_without_history(lore) -> None:
    summarizer, _store = lore
    assert await summarizer.summarize_recent() is None


@pytest.mark.asyncio
async def test_prune_old_lore_keeps_recent_entries(lore) -> None:
    summarizer, store = lore
    for index in range(7):
        await store.execute(
            "INSERT INTO project_lore (id, summary, created_at) VALUES (?, ?, datetime('now'))",
            (f"id-{index}", f"summary-{index}"),
        )
    await summarizer.prune_old_lore(keep=5)
    row = await store.fetchone("SELECT COUNT(*) AS count FROM project_lore")
    assert row["count"] == 5
