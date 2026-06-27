"""Repository indexer tests."""

from __future__ import annotations

import pytest
from athena.memory.indexer import Indexer
from athena.memory.repository_graph import RepositoryGraph
from athena.memory.store import MemoryStore
from tests.helpers.git_repo import git_commit_all


@pytest.fixture
async def indexer(git_workspace):
    store = MemoryStore(git_workspace / ".athena" / "memory.db")
    await store.initialize()
    graph = RepositoryGraph(store)
    return Indexer(git_workspace, store, graph), store


@pytest.mark.asyncio
async def test_full_index_processes_source_files(indexer) -> None:
    engine, store = indexer
    result = await engine.full_index()
    assert result.files_processed >= 2
    row = await store.fetchone("SELECT COUNT(*) AS count FROM files")
    assert row["count"] >= 2
    await store.close()


@pytest.mark.asyncio
async def test_incremental_index_detects_new_file(indexer, git_workspace) -> None:
    engine, store = indexer
    first = await engine.full_index()
    (git_workspace / "src" / "util.py").write_text("def helper():\n    pass\n", encoding="utf-8")
    git_commit_all(git_workspace, "Add util")
    second = await engine.incremental_index(first.commit)
    assert second.files_processed >= 1
    await store.close()


@pytest.mark.asyncio
async def test_incremental_index_handles_deleted_file(indexer, git_workspace) -> None:
    engine, store = indexer
    first = await engine.full_index()
    (git_workspace / "src" / "app.py").unlink()
    git_commit_all(git_workspace, "Remove app")
    second = await engine.incremental_index(first.commit)
    assert second.status == "completed"
    row = await store.fetchone("SELECT path FROM files WHERE path = ?", ("src/app.py",))
    assert row is None
    await store.close()


@pytest.mark.asyncio
async def test_import_graph_edges_created(indexer) -> None:
    engine, store = indexer
    (engine._workspace_root / "src" / "consumer.py").write_text(
        "from app import main\n", encoding="utf-8"
    )
    await engine.full_index()
    row = await store.fetchone(
        "SELECT COUNT(*) AS count FROM graph_edges WHERE edge_type = 'IMPORTS'"
    )
    assert row["count"] >= 1
    await store.close()


@pytest.mark.asyncio
async def test_no_changes_returns_zero_processed(indexer) -> None:
    engine, store = indexer
    first = await engine.full_index()
    second = await engine.incremental_index(first.commit)
    assert second.files_processed == 0
    await store.close()
