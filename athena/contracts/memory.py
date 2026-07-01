"""Memory and history contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal
from uuid import UUID, uuid4

from pydantic import Field

from athena.contracts.base import FrozenModel, VersionedModel

if TYPE_CHECKING:
    from athena.contracts.results import ConsultationResult


class ModuleSummary(FrozenModel):
    id: str
    name: str
    path: str
    summary: str | None = None


class DesignDecisionInput(FrozenModel):
    decision: str
    rationale: str | None = None
    affects: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class DesignDecision(VersionedModel):
    id: UUID = Field(default_factory=uuid4)
    decision: str
    rationale: str | None = None
    affects: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=UTC))
    source: Literal["remember", "consultation", "import"] = "remember"


class GraphSlice(FrozenModel):
    nodes: list[str] = Field(default_factory=list)
    edges: list[tuple[str, str, str]] = Field(default_factory=list)


class EmbeddingHit(FrozenModel):
    file_path: str
    chunk_index: int
    score: float
    snippet: str


class ProjectMemorySnapshot(FrozenModel):
    snapshot_id: str
    architecture_summary: str | None = None
    modules: list[ModuleSummary] = Field(default_factory=list)
    conventions: list[str] = Field(default_factory=list)
    recent_decisions: list[DesignDecision] = Field(default_factory=list)
    relevant_subgraph: GraphSlice | None = None
    embedding_hits: list[EmbeddingHit] = Field(default_factory=list)
    graph_affecting_decisions: list[DesignDecision] = Field(default_factory=list)
    prior_consultations_summary: str | None = None
    project_lore_summary: str | None = None


class IndexStatus(FrozenModel):
    state: Literal["idle", "running", "error", "ready"] = "idle"
    last_full_index_at: datetime | None = None
    last_incremental_at: datetime | None = None
    files_indexed: int = 0
    modules_indexed: int = 0
    error_message: str | None = None


class IndexResult(FrozenModel):
    status: str
    mode: str
    files_processed: int = 0
    modules_updated: int = 0
    duration_ms: int = 0
    commit: str | None = None


class HistoryEntry(VersionedModel):
    id: UUID
    timestamp: datetime
    advisor_type: str
    question: str
    session_context_hash: str
    result: ConsultationResult
    followed: bool | None = None
    outcome: str | None = None
    git_commit: str | None = None


class HistoryFilter(FrozenModel):
    advisor_type: str | None = None
    limit: int = 10
    since: datetime | None = None
    consultation_id: UUID | None = None


def _rebuild_history_entry() -> None:
    from athena.contracts.results import ConsultationResult

    HistoryEntry.model_rebuild(_types_namespace={"ConsultationResult": ConsultationResult})


_rebuild_history_entry()
