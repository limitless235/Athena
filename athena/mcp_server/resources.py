"""MCP resources."""

from __future__ import annotations

import json

from mcp.types import Resource


def list_resources() -> list[Resource]:
    return [
        Resource(
            uri="athena://profiles",
            name="Advisor Profiles",
            description="Available Athena advisor profiles",
            mimeType="application/json",
        ),
        Resource(
            uri="athena://status",
            name="Athena Status",
            description="Project memory and provider status",
            mimeType="application/json",
        ),
    ]


async def read_resource(runtime, uri: str) -> str:
    if uri == "athena://profiles":
        payload = {
            "schema_version": "1.0.0",
            "advisors": [
                {
                    "id": profile.id,
                    "display_name": profile.display_name,
                    "description": profile.description,
                    "default_mode": profile.default_mode,
                    "version": profile.version,
                }
                for profile in runtime.profile_registry.list_profiles()
            ],
        }
        return json.dumps(payload, indent=2)
    if uri == "athena://status":
        from athena.mcp_server.tools import handle_athena_status

        contents = await handle_athena_status(runtime, {})
        return contents[0].text
    raise ValueError(f"Unknown resource: {uri}")
