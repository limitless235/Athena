"""Repository graph extended tests."""

from __future__ import annotations

import json

import pytest
from athena.memory.repository_graph import RepositoryGraph
from athena.memory.store import MemoryStore


@pytest.fixture
async def graph(tmp_path):
    store = MemoryStore(tmp_path / "graph.db")
    await store.initialize()
    repo = RepositoryGraph(store)
    yield repo, store
    await store.close()


@pytest.mark.asyncio
async def test_modules_for_files_returns_unique_modules(graph) -> None:
    repo, store = graph
    await store.execute(
        "INSERT INTO files (path, module_id) VALUES (?, ?), (?, ?)",
        ("src/a.py", "src", "src/b.py", "src"),
    )
    modules = await repo.modules_for_files(["src/a.py", "src/b.py"])
    assert modules == ["src"]


@pytest.mark.asyncio
async def test_decisions_affecting_filters_by_module(graph) -> None:
    repo, store = graph
    decision_id = "00000000-0000-4000-8000-000000000001"
    await store.execute(
        """
        INSERT INTO design_decisions (id, decision, rationale, affects_json, tags_json, source, created_at)
        VALUES (?, ?, ?, ?, '[]', 'remember', datetime('now'))
        """,
        (decision_id, "Use JWT", "stateless", json.dumps(["src"])),
    )
    decisions = await repo.decisions_affecting(["src"])
    assert len(decisions) == 1
    assert decisions[0].decision == "Use JWT"


@pytest.mark.asyncio
async def test_expand_from_multiple_seeds(graph) -> None:
    repo, _store = graph
    await repo.upsert_edge("mod-a", "mod-b", "IMPORTS")
    await repo.upsert_edge("mod-c", "mod-d", "IMPORTS")
    slice_ = await repo.expand(["mod-a", "mod-c"], depth=1)
    assert "mod-a" in slice_.nodes
    assert "mod-c" in slice_.nodes
    assert "mod-b" in slice_.nodes
    assert "mod-d" in slice_.nodes


@pytest.mark.asyncio
async def test_find_symbols_by_name(graph) -> None:
    repo, store = graph
    await store.execute(
        """
        INSERT INTO symbols (id, name, kind, file_path, line)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("src/app.py:function:main:1", "main", "function", "src/app.py", 1),
    )
    matches = await repo.find_symbols("main")
    assert len(matches) == 1
    assert matches[0]["file_path"] == "src/app.py"


@pytest.mark.asyncio
async def test_stats_returns_counts(graph) -> None:
    repo, store = graph
    await store.execute("INSERT INTO modules (id, name, path) VALUES (?, ?, ?)", ("src", "src", "src"))
    await repo.upsert_edge("src", "os", "IMPORTS")
    stats = await repo.stats()
    assert stats["modules"] == 1
    assert stats["edges"] == 1
