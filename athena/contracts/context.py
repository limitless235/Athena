"""Context and provider message contracts."""

from __future__ import annotations

from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field

from athena.contracts.base import FrozenModel, VersionedModel
from athena.contracts.planning import ModelRef


class ContextSection(FrozenModel):
    name: str
    priority: int
    content: str
    token_count: int = 0
    truncated: bool = False


class ConsultationContext(FrozenModel):
    system_prompt: str
    user_message: str
    token_estimate: int = 0
    sections: list[ContextSection] = Field(default_factory=list)
    memory_snapshot_id: str | None = None
    git_commit: str | None = None


class Message(FrozenModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ProviderRequest(VersionedModel):
    request_id: UUID = Field(default_factory=uuid4)
    model: ModelRef
    messages: list[Message]
    max_tokens: int = 4096
    temperature: float = 0.2
    stream: bool = False
    timeout_ms: int = 60000
    metadata: dict[str, str] = Field(default_factory=dict)


class TokenUsage(FrozenModel):
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class ProviderResponse(FrozenModel):
    request_id: UUID
    content: str
    finish_reason: str = "stop"
    usage: TokenUsage = Field(default_factory=TokenUsage)
    cost_usd: float = 0.0
    latency_ms: int = 0
    raw: dict[str, object] | None = None
