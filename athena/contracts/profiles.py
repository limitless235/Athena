"""Profile configuration contracts."""

from __future__ import annotations

from pydantic import Field

from athena.contracts.base import ConsultationMode, FrozenModel


class CapabilityProfile(FrozenModel):
    id: str
    capabilities: list[str]
    min_scores: dict[str, float] = Field(default_factory=dict)
    description: str | None = None
    prompt_addon: str | None = None


class AdvisorProfile(FrozenModel):
    id: str
    display_name: str
    description: str
    version: str = "1.0.0"
    capability_profiles: list[str]
    capability_weights: dict[str, float] = Field(default_factory=dict)
    capability_addons: list[str] = Field(default_factory=list)
    default_mode: ConsultationMode = "standard"
    prompt_template: str
    output_schema: str = "default"
    extends: str | None = None
    prompt_mode: str = "replace"
    deprecated: bool = False
