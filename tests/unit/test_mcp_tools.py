"""MCP tool handler tests."""

from __future__ import annotations

import json

import pytest
from athena.exceptions import AdvisorNotFoundError
from athena.mcp_server import tools as mcp_tools


@pytest.mark.asyncio
async def test_consult_tool_returns_structured_json(runtime_with_mock) -> None:
    runtime, _mock = runtime_with_mock
    contents = await mcp_tools.handle_consult(
        runtime,
        {
            "advisor_type": "architecture",
            "question": "Split auth module?",
            "session_context": {"goal": "Refactor"},
        },
    )
    payload = json.loads(contents[0].text)
    assert payload["summary"]
    assert payload["advisor_type"] == "architecture"


@pytest.mark.asyncio
async def test_athena_status_schema(runtime) -> None:
    contents = await mcp_tools.handle_athena_status(runtime, {})
    payload = json.loads(contents[0].text)
    assert payload["schema_version"] == "1.0.0"
    assert "memory" in payload
    assert "providers" in payload


@pytest.mark.asyncio
async def test_athena_index_tool(runtime) -> None:
    contents = await mcp_tools.handle_athena_index(runtime, {"mode": "full"})
    payload = json.loads(contents[0].text)
    assert payload["status"] == "completed"


@pytest.mark.asyncio
async def test_athena_remember_tool(runtime) -> None:
    contents = await mcp_tools.handle_athena_remember(
        runtime,
        {
            "decision": "Use event-driven auth",
            "rationale": "Scales better",
            "affects": ["src/auth"],
        },
    )
    payload = json.loads(contents[0].text)
    assert payload["decision"] == "Use event-driven auth"
    assert payload["id"]


@pytest.mark.asyncio
async def test_get_consultation_history_after_consult(runtime_with_mock) -> None:
    runtime, _mock = runtime_with_mock
    await mcp_tools.handle_consult(
        runtime,
        {"advisor_type": "architecture", "question": "History test?"},
    )
    contents = await mcp_tools.handle_get_consultation_history(runtime, {"limit": 5})
    payload = json.loads(contents[0].text)
    assert payload["total"] >= 1
    assert payload["entries"]


@pytest.mark.asyncio
async def test_athena_search_tool(git_runtime) -> None:
    await git_runtime.project_memory.index(mode="full")
    contents = await mcp_tools.handle_athena_search(
        git_runtime,
        {"query": "main function", "top_k": 3},
    )
    payload = json.loads(contents[0].text)
    assert payload["schema_version"] == "1.0.0"
    assert "hits" in payload


@pytest.mark.asyncio
async def test_consult_unknown_advisor_raises(runtime) -> None:
    with pytest.raises(AdvisorNotFoundError):
        await mcp_tools.handle_consult(
            runtime,
            {"advisor_type": "nonexistent", "question": "Bad advisor"},
        )
