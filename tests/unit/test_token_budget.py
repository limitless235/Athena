"""Token budget manager tests."""

from __future__ import annotations

from athena.contracts.context import ContextSection
from athena.core.token_budget import TokenBudgetManager


def test_allocate_respects_priority_order() -> None:
    manager = TokenBudgetManager(max_tokens=20)
    sections = [
        ContextSection(name="files", priority=3, content="low priority " * 20, token_count=0),
        ContextSection(name="question", priority=1, content="high priority", token_count=0),
    ]
    allocated = manager.allocate(sections, priorities={"question": 1, "files": 3})
    question = next(item for item in allocated if item.name == "question")
    assert question.content == "high priority"
    assert question.truncated is False


def test_allocate_truncates_when_over_budget() -> None:
    manager = TokenBudgetManager(max_tokens=10)
    sections = [
        ContextSection(name="files", priority=3, content="x" * 500, token_count=0),
    ]
    allocated = manager.allocate(sections)
    assert allocated[0].truncated is True
    assert len(allocated[0].content) < 500


def test_estimate_returns_positive_for_nonempty_text() -> None:
    manager = TokenBudgetManager()
    assert manager.estimate("hello world") >= 1
