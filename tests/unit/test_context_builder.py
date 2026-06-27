"""Context builder tests."""

from __future__ import annotations

import pytest
from athena.config.loader import load_advisor_profiles
from athena.contracts.requests import ConsultationRequest, SessionContext
from athena.core.context_builder import ContextBuilder
from athena.core.token_budget import TokenBudgetManager
from athena.exceptions import ContextBuildError
from athena.prompts.composer import PromptComposer, PromptLoader


@pytest.fixture
async def context_builder(git_runtime):
    from pathlib import Path

    package_prompts = Path(__file__).resolve().parents[2] / "athena" / "prompts"
    loader = PromptLoader(package_prompts)
    composer = PromptComposer(loader, git_runtime.config.data_dir / "prompts")
    return ContextBuilder(
        git_runtime.project_memory,
        composer,
        TokenBudgetManager(max_tokens=500),
        git_runtime.config.workspace_root,
    )


@pytest.mark.asyncio
async def test_session_context_included_in_user_packet(context_builder) -> None:
    profile = load_advisor_profiles()["architecture"]
    request = ConsultationRequest(
        advisor_type="architecture",
        question="How should modules be split?",
        session_context=SessionContext(goal="Modularize auth", current_plan="Extract service layer"),
    )
    context = await context_builder.build(request, profile)
    assert "How should modules be split?" in context.user_message
    assert context.system_prompt


@pytest.mark.asyncio
async def test_project_memory_enrichment_after_index(context_builder, git_runtime) -> None:
    await git_runtime.project_memory.index(mode="full")
    profile = load_advisor_profiles()["architecture"]
    request = ConsultationRequest(
        advisor_type="architecture",
        question="What modules exist?",
        session_context=SessionContext(relevant_files=["src/app.py"]),
    )
    context = await context_builder.build(request, profile)
    assert context.token_estimate >= 0
    assert context.git_commit


@pytest.mark.asyncio
async def test_skip_memory_when_requested(context_builder, git_runtime) -> None:
    await git_runtime.project_memory.index(mode="full")
    profile = load_advisor_profiles()["architecture"]
    request = ConsultationRequest(
        advisor_type="architecture",
        question="Fast consult",
        session_context=SessionContext(relevant_files=["src/app.py"]),
    )
    context = await context_builder.build(request, profile, skip_memory=True)
    assert context.user_message


@pytest.mark.asyncio
async def test_path_traversal_rejected(context_builder) -> None:
    with pytest.raises(ContextBuildError):
        await context_builder.enrich_files(["../../etc/passwd"], budget_tokens=1000)


@pytest.mark.asyncio
async def test_token_budget_truncates_large_files(context_builder, git_runtime) -> None:
    large_file = git_runtime.config.workspace_root / "src" / "large.py"
    large_file.write_text("x = 1\n" * 5000, encoding="utf-8")
    sections = await context_builder.enrich_files(["src/large.py"], budget_tokens=50)
    assert sections
    assert sections[0].truncated is True
