"""Project memory facade."""

from __future__ import annotations

import subprocess
import time
import uuid
from datetime import datetime

from athena.contracts.base import MemoryFreshness
from athena.contracts.memory import (
    DesignDecision,
    DesignDecisionInput,
    IndexResult,
    IndexStatus,
    ModuleSummary,
    ProjectMemorySnapshot,
)
from athena.memory.consultation_memory import ConsultationMemory
from athena.memory.indexer import Indexer
from athena.memory.repository_graph import RepositoryGraph
from athena.memory.store import MemoryStore


class ProjectMemory:
    def __init__(
        self,
        store: MemoryStore,
        indexer: Indexer,
        graph: RepositoryGraph,
        consultation_memory: ConsultationMemory,
        workspace_root,
    ) -> None:
        self._store = store
        self._indexer = indexer
        self._graph = graph
        self._consultation_memory = consultation_memory
        self._workspace_root = workspace_root

    async def ensure_fresh(self, *, max_commits_behind: int = 5) -> MemoryFreshness:
        freshness = await self.status_freshness()
        if freshness.commits_behind > max_commits_behind:
            await self._indexer.incremental_index(freshness.last_indexed_commit)
            freshness = await self.status_freshness()
        return freshness

    async def snapshot(
        self,
        *,
        relevant_files: list[str] | None = None,
        query: str | None = None,
        skip_enrichment: bool = False,
    ) -> ProjectMemorySnapshot:
        row = await self._store.fetchone("SELECT architecture_summary FROM index_state WHERE id = 1")
        modules_rows = await self._store.fetchall("SELECT id, name, path, summary FROM modules LIMIT 50")
        modules = [
            ModuleSummary(id=row["id"], name=row["name"], path=row["path"], summary=row["summary"])
            for row in modules_rows
        ]
        decisions_rows = await self._store.fetchall(
            "SELECT id, decision, rationale, affects_json, source, created_at FROM design_decisions ORDER BY created_at DESC LIMIT 5"
        )
        decisions = [
            DesignDecision(
                id=row["id"],
                decision=row["decision"],
                rationale=row["rationale"],
                affects=[],
                created_at=datetime.fromisoformat(row["created_at"]),
                source=row["source"],
            )
            for row in decisions_rows
        ]
        subgraph = None
        if relevant_files and not skip_enrichment:
            module_id = await self._graph.find_module_for_file(relevant_files[0])
            if module_id:
                subgraph = await self._graph.get_module_neighbors(module_id)
        summary = row["architecture_summary"] if row else None
        return ProjectMemorySnapshot(
            snapshot_id=str(uuid.uuid4()),
            architecture_summary=summary,
            modules=modules,
            conventions=[],
            recent_decisions=decisions,
            relevant_subgraph=subgraph,
        )

    async def remember_decision(self, decision: DesignDecisionInput) -> DesignDecision:
        stored = DesignDecision(
            decision=decision.decision,
            rationale=decision.rationale,
            affects=list(decision.affects),
            source="remember",
        )
        await self._store.execute(
            """
            INSERT INTO design_decisions (id, decision, rationale, affects_json, tags_json, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(stored.id),
                stored.decision,
                stored.rationale,
                "[]",
                "[]",
                stored.source,
                stored.created_at.isoformat(),
            ),
        )
        return stored

    async def status(self) -> IndexStatus:
        row = await self._store.fetchone("SELECT * FROM index_state WHERE id = 1")
        if row is None:
            return IndexStatus()
        return IndexStatus(
            state="ready" if row["files_indexed"] else "idle",
            last_full_index_at=(
                datetime.fromisoformat(row["last_full_index_at"]) if row["last_full_index_at"] else None
            ),
            last_incremental_at=(
                datetime.fromisoformat(row["last_incremental_at"]) if row["last_incremental_at"] else None
            ),
            files_indexed=row["files_indexed"],
            modules_indexed=row["modules_indexed"],
        )

    async def status_freshness(self) -> MemoryFreshness:
        row = await self._store.fetchone("SELECT last_indexed_commit FROM index_state WHERE id = 1")
        last_indexed = row["last_indexed_commit"] if row else None
        current = await self.current_commit()
        commits_behind = self._commits_behind(last_indexed, current)
        age_seconds = 0
        if row and row["last_indexed_commit"]:
            age_seconds = int(time.time())
        return MemoryFreshness(
            last_indexed_commit=last_indexed,
            current_commit=current,
            commits_behind=commits_behind,
            index_age_seconds=age_seconds,
            files_stale_count=commits_behind,
        )

    async def current_commit(self) -> str | None:
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=self._workspace_root,
                check=True,
                capture_output=True,
                text=True,
            )
            return result.stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            return None

    async def index(self, mode: str = "incremental") -> IndexResult:
        if mode == "full":
            return await self._indexer.full_index()
        freshness = await self.status_freshness()
        return await self._indexer.incremental_index(freshness.last_indexed_commit)

    def _commits_behind(self, last_indexed: str | None, current: str | None) -> int:
        if not last_indexed or not current or last_indexed == current:
            return 0
        try:
            result = subprocess.run(
                ["git", "rev-list", "--count", f"{last_indexed}..HEAD"],
                cwd=self._workspace_root,
                check=True,
                capture_output=True,
                text=True,
            )
            return int(result.stdout.strip())
        except (subprocess.CalledProcessError, FileNotFoundError):
            return 0
