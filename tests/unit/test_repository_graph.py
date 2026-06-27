"""Repository graph tests."""

from __future__ import annotations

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
async def test_upsert_and_query_neighbors(graph) -> None:
    repo, _store = graph
    await repo.upsert_edge("module-a", "module-b", "IMPORTS")
    await repo.upsert_edge("module-b", "module-c", "IMPORTS")
    slice_ = await repo.get_module_neighbors("module-a", depth=2)
    assert "module-a" in slice_.nodes
    assert "module-c" in slice_.nodes


@pytest.mark.asyncio
async def test_find_module_for_file(graph) -> None:
    repo, store = graph
    await store.execute(
        "INSERT INTO files (path, module_id) VALUES (?, ?)",
        ("src/app.py", "src"),
    )
    module_id = await repo.find_module_for_file("src/app.py")
    assert module_id == "src"


@pytest.mark.asyncio
async def test_duplicate_edge_is_idempotent(graph) -> None:
    repo, store = graph
    await repo.upsert_edge("a", "b", "IMPORTS")
    await repo.upsert_edge("a", "b", "IMPORTS")
    rows = await store.fetchall("SELECT COUNT(*) AS count FROM graph_edges")
    assert rows[0]["count"] == 1
