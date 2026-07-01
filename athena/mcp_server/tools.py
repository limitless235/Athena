"""MCP tool handlers."""

from __future__ import annotations

import json
from typing import Any

from mcp.types import TextContent

from athena.contracts.memory import DesignDecisionInput, HistoryFilter
from athena.contracts.requests import ConsultationRequest, SessionContext
from athena.contracts.results import ConsultationResult


async def handle_consult(runtime, arguments: dict[str, Any]) -> list[TextContent]:
    request = ConsultationRequest(
        advisor_type=arguments["advisor_type"],
        question=arguments["question"],
        session_context=SessionContext.model_validate(arguments.get("session_context") or {}),
        mode=arguments.get("mode", "standard"),
    )
    result = await runtime.engine.consult(request)
    return [_json_content(result)]


async def handle_athena_status(runtime, arguments: dict[str, Any]) -> list[TextContent]:
    freshness = await runtime.project_memory.status_freshness()
    index_status = await runtime.project_memory.status()
    providers = await runtime.provider_registry.health_status()
    payload = {
        "schema_version": "1.0.0",
        "workspace_root": str(runtime.config.workspace_root),
        "memory": {
            "state": index_status.state,
            "last_indexed_commit": freshness.last_indexed_commit,
            "commits_behind": freshness.commits_behind,
            "index_age_seconds": freshness.index_age_seconds,
            "files_indexed": index_status.files_indexed,
            "modules_indexed": index_status.modules_indexed,
            "graph": await runtime.project_memory.graph_stats(),
        },
        "providers": [
            {"id": provider_id, "available": status.healthy, "message": status.message}
            for provider_id, status in providers
        ],
        "profiles_loaded": len(runtime.profile_registry.list_profiles()),
        "models_registered": len(runtime.config.model_registry.models),
    }
    return [TextContent(type="text", text=json.dumps(payload, indent=2))]


async def handle_athena_index(runtime, arguments: dict[str, Any]) -> list[TextContent]:
    mode = arguments.get("mode", "incremental")
    result = await runtime.project_memory.index(mode=mode)
    return [TextContent(type="text", text=json.dumps(result.model_dump(mode="json"), indent=2))]


async def handle_athena_remember(runtime, arguments: dict[str, Any]) -> list[TextContent]:
    decision = await runtime.project_memory.remember_decision(
        DesignDecisionInput(
            decision=arguments["decision"],
            rationale=arguments.get("rationale"),
            affects=arguments.get("affects") or [],
            tags=arguments.get("tags") or [],
        )
    )
    payload = {
        "schema_version": "1.0.0",
        "id": str(decision.id),
        "stored_at": decision.created_at.isoformat(),
        "decision": decision.decision,
    }
    return [TextContent(type="text", text=json.dumps(payload, indent=2))]


async def handle_athena_search(runtime, arguments: dict[str, Any]) -> list[TextContent]:
    query = arguments["query"]
    top_k = int(arguments.get("top_k", 8))
    hits = await runtime.project_memory.search(query, top_k=top_k)
    payload = {
        "schema_version": "1.0.0",
        "query": query,
        "hits": [hit.model_dump() for hit in hits],
        "total": len(hits),
    }
    return [TextContent(type="text", text=json.dumps(payload, indent=2))]


async def handle_get_consultation_history(runtime, arguments: dict[str, Any]) -> list[TextContent]:
    from uuid import UUID

    consultation_id = arguments.get("consultation_id")
    history_filter = HistoryFilter(
        advisor_type=arguments.get("advisor_type"),
        limit=arguments.get("limit", 10),
        consultation_id=UUID(consultation_id) if consultation_id else None,
    )
    entries = await runtime.engine._history_store.list(history_filter)
    payload = {
        "schema_version": "1.0.0",
        "entries": [entry.model_dump(mode="json") for entry in entries],
        "total": len(entries),
    }
    return [TextContent(type="text", text=json.dumps(payload, indent=2))]


def _json_content(result: ConsultationResult) -> TextContent:
    return TextContent(type="text", text=result.model_dump_json(indent=2))
