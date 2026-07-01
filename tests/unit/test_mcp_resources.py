"""MCP resource tests."""

from __future__ import annotations

import json

import pytest
from athena.mcp_server import resources as mcp_resources


@pytest.mark.asyncio
async def test_graph_resource_returns_stats(git_runtime) -> None:
    await git_runtime.project_memory.index(mode="full")
    text = await mcp_resources.read_resource(git_runtime, "athena://graph")
    payload = json.loads(text)
    assert payload["schema_version"] == "1.0.0"
    assert payload["stats"]["modules"] >= 1
    assert "modules" in payload
