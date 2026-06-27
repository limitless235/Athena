"""Inbound request contracts."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import Field, field_validator

from athena.contracts.base import ConsultationMode, VersionedModel


class SessionContext(VersionedModel):
    goal: str | None = None
    current_plan: str | None = None
    relevant_files: list[str] = Field(default_factory=list, max_length=50)
    recent_errors: list[str] = Field(default_factory=list, max_length=20)
    attempts: list[str] = Field(default_factory=list, max_length=20)
    open_files: list[str] = Field(default_factory=list)


class ConsultConstraints(VersionedModel):
    max_cost_usd: float | None = Field(default=None, gt=0)
    max_latency_ms: int | None = Field(default=None, gt=0)
    provider_allowlist: list[str] | None = None
    provider_denylist: list[str] = Field(default_factory=list)
    require_local: bool = False
    privacy_redact: bool = False


class ConsultationRequest(VersionedModel):
    consultation_id: UUID = Field(default_factory=uuid4)
    advisor_type: str
    question: str = Field(min_length=1, max_length=32000)
    session_context: SessionContext = Field(default_factory=SessionContext)
    mode: ConsultationMode = "standard"
    constraints: ConsultConstraints = Field(default_factory=ConsultConstraints)
    metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        return value.strip()
