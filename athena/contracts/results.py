"""Outbound result contracts."""

from __future__ import annotations

from uuid import UUID

from pydantic import Field

from athena.contracts.base import MemoryFreshness, VersionedModel
from athena.contracts.planning import ExecutionMetadata


class ParsedAdvice(VersionedModel):
    summary: str
    reasoning: str = ""
    recommendations: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    next_steps: list[str] = Field(default_factory=list)


class ConsultationResult(VersionedModel):
    consultation_id: UUID
    advisor_type: str
    summary: str
    reasoning: str = ""
    recommendations: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    next_steps: list[str] = Field(default_factory=list)
    suggested_advisor_type: str | None = None
    memory_freshness: MemoryFreshness | None = None
    execution: ExecutionMetadata | None = None
    warnings: list[str] = Field(default_factory=list)
    cached: bool = False
