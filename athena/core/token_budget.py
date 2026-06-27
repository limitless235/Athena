"""Token budget management."""

from __future__ import annotations

from athena.contracts.context import ContextSection
from athena.providers.provider_base import estimate_tokens_simple


class TokenBudgetManager:
    def __init__(self, max_tokens: int = 12000) -> None:
        self._max_tokens = max_tokens

    def estimate(self, text: str) -> int:
        return estimate_tokens_simple(text)

    def allocate(
        self,
        sections: list[ContextSection],
        priorities: dict[str, int] | None = None,
    ) -> list[ContextSection]:
        priority_map = priorities or {}
        ordered = sorted(
            sections,
            key=lambda section: priority_map.get(section.name, section.priority),
        )
        remaining = self._max_tokens
        allocated: list[ContextSection] = []
        for section in ordered:
            tokens = self.estimate(section.content)
            if tokens <= remaining:
                allocated.append(
                    section.model_copy(update={"token_count": tokens, "truncated": False})
                )
                remaining -= tokens
                continue
            if remaining <= 0:
                allocated.append(section.model_copy(update={"content": "", "token_count": 0, "truncated": True}))
                continue
            char_limit = max(remaining * 4, 0)
            truncated_content = section.content[:char_limit]
            allocated.append(
                section.model_copy(
                    update={
                        "content": truncated_content,
                        "token_count": self.estimate(truncated_content),
                        "truncated": True,
                    }
                )
            )
            remaining = 0
        return sorted(allocated, key=lambda section: section.priority)
