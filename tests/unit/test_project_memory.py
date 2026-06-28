"""Project memory tests."""

from __future__ import annotations

import pytest
from athena.contracts.memory import DesignDecisionInput


@pytest.mark.asyncio
async def test_sqlite_initializes_on_runtime_creation(git_runtime) -> None:
    assert git_runtime.memory_store.db_path.exists()


@pytest.mark.asyncio
async def test_full_index_updates_state(git_runtime) -> None:
    result = await git_runtime.project_memory.index(mode="full")
    assert result.status == "completed"
    status = await git_runtime.project_memory.status()
    assert status.files_indexed > 0


@pytest.mark.asyncio
async def test_remember_decision_persists(git_runtime) -> None:
    stored = await git_runtime.project_memory.remember_decision(
        DesignDecisionInput(
            decision="Use JWT for mobile clients",
            rationale="Stateless auth",
            affects=["src/auth"],
        )
    )
    snapshot = await git_runtime.project_memory.snapshot()
    assert any(item.decision == stored.decision for item in snapshot.recent_decisions)


@pytest.mark.asyncio
async def test_freshness_tracks_git_commit(git_runtime) -> None:
    await git_runtime.project_memory.index(mode="full")
    freshness = await git_runtime.project_memory.status_freshness()
    assert freshness.last_indexed_commit is not None
    assert freshness.commits_behind == 0


@pytest.mark.asyncio
async def test_stale_detection_after_new_commit(git_runtime, git_workspace) -> None:
    await git_runtime.project_memory.index(mode="full")
    (git_workspace / "src" / "new.py").write_text("print('new')\n", encoding="utf-8")
    from tests.helpers.git_repo import git_commit_all

    git_commit_all(git_workspace, "Add new file")
    freshness = await git_runtime.project_memory.status_freshness()
    assert freshness.commits_behind >= 1


@pytest.mark.asyncio
async def test_snapshot_includes_embedding_hits_after_index(git_runtime) -> None:
    await git_runtime.project_memory.index(mode="full")
    snapshot = await git_runtime.project_memory.snapshot(
        relevant_files=["src/app.py"],
        query="main function entry point",
        advisor_type="architecture",
    )
    assert snapshot.architecture_summary
    assert isinstance(snapshot.embedding_hits, list)


@pytest.mark.asyncio
async def test_remember_decision_creates_affects_edges(git_runtime) -> None:
    stored = await git_runtime.project_memory.remember_decision(
        DesignDecisionInput(
            decision="Use JWT for mobile clients",
            rationale="Stateless auth",
            affects=["src"],
        )
    )
    row = await git_runtime.memory_store.fetchone(
        "SELECT COUNT(*) AS count FROM graph_edges WHERE edge_type = 'AFFECTS' AND src = ?",
        (str(stored.id),),
    )
    assert row["count"] == 1


@pytest.mark.asyncio
async def test_architecture_summary_available_after_index(git_runtime) -> None:
    await git_runtime.project_memory.index(mode="full")
    snapshot = await git_runtime.project_memory.snapshot()
    assert snapshot.architecture_summary
