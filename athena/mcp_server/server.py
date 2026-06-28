"""Athena MCP server entrypoint."""

from __future__ import annotations

import asyncio

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool

from athena.bootstrap import create_athena_runtime, resolve_workspace_root
from athena.exceptions import AthenaError
from athena.mcp_server import prompts as mcp_prompts
from athena.mcp_server import resources as mcp_resources
from athena.mcp_server import tools as mcp_tools

server = Server("athena")
_runtime = None


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="consult",
            description=(
                "Consult Athena for expert engineering advice. Advisor types include "
                "architecture, security, debugging, planning, review, optimization, documentation."
            ),
            inputSchema={
                "type": "object",
                "required": ["advisor_type", "question"],
                "properties": {
                    "advisor_type": {"type": "string"},
                    "question": {"type": "string"},
                    "session_context": {"type": "object"},
                    "mode": {"type": "string"},
                    "constraints": {"type": "object"},
                },
            },
        ),
        Tool(name="athena_status", description="Return Athena project memory and provider status", inputSchema={"type": "object", "properties": {}}),
        Tool(name="athena_index", description="Trigger project memory indexing", inputSchema={"type": "object", "properties": {"mode": {"type": "string"}, "paths": {"type": "array", "items": {"type": "string"}}}}),
        Tool(name="athena_remember", description="Persist a design decision to project memory", inputSchema={"type": "object", "required": ["decision"], "properties": {"decision": {"type": "string"}, "rationale": {"type": "string"}, "affects": {"type": "array", "items": {"type": "string"}}, "tags": {"type": "array", "items": {"type": "string"}}}}),
        Tool(name="athena_search", description="Semantic search over indexed project memory", inputSchema={"type": "object", "required": ["query"], "properties": {"query": {"type": "string"}, "top_k": {"type": "integer"}}}),
        Tool(name="get_consultation_history", description="Retrieve prior consultations", inputSchema={"type": "object", "properties": {"advisor_type": {"type": "string"}, "limit": {"type": "integer"}, "since": {"type": "string"}, "consultation_id": {"type": "string"}}}),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict):
    runtime = await _ensure_runtime()
    try:
        if name == "consult":
            return await mcp_tools.handle_consult(runtime, arguments)
        if name == "athena_status":
            return await mcp_tools.handle_athena_status(runtime, arguments)
        if name == "athena_index":
            return await mcp_tools.handle_athena_index(runtime, arguments)
        if name == "athena_remember":
            return await mcp_tools.handle_athena_remember(runtime, arguments)
        if name == "athena_search":
            return await mcp_tools.handle_athena_search(runtime, arguments)
        if name == "get_consultation_history":
            return await mcp_tools.handle_get_consultation_history(runtime, arguments)
        raise ValueError(f"Unknown tool: {name}")
    except AthenaError as exc:
        from mcp.types import TextContent

        return [TextContent(type="text", text=str(exc.to_dict()))]


@server.list_resources()
async def list_resources():
    return mcp_resources.list_resources()


@server.read_resource()
async def read_resource(uri: str):
    runtime = await _ensure_runtime()
    text = await mcp_resources.read_resource(runtime, uri)
    from mcp.types import TextResourceContents

    return TextResourceContents(uri=uri, mimeType="application/json", text=text)


@server.list_prompts()
async def list_prompts():
    return mcp_prompts.list_prompts()


@server.get_prompt()
async def get_prompt(name: str, arguments: dict[str, str] | None = None):
    return mcp_prompts.get_prompt_messages(name, arguments or {})


async def _ensure_runtime():
    global _runtime
    if _runtime is None:
        workspace = resolve_workspace_root()
        _runtime = await create_athena_runtime(workspace)
    return _runtime


async def run_server() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main() -> None:
    asyncio.run(run_server())


if __name__ == "__main__":
    main()
