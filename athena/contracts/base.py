"""Base contract types."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1.0.0"

ConsultationMode = Literal[
    "standard",
    "consensus",
    "local_first",
    "budget",
    "premium",
    "fast",
    "security",
]


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class VersionedModel(FrozenModel):
    schema_version: str = Field(default=SCHEMA_VERSION)


class MemoryFreshness(FrozenModel):
    last_indexed_commit: str | None = None
    current_commit: str | None = None
    commits_behind: int = 0
    index_age_seconds: int = 0
    files_stale_count: int = 0
