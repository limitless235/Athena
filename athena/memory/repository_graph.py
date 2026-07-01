"""Repository graph queries."""

from __future__ import annotations

import json
from datetime import datetime

from athena.contracts.memory import DesignDecision, GraphSlice
from athena.memory.store import MemoryStore


class RepositoryGraph:
    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    async def get_module_neighbors(self, module_id: str, depth: int = 1) -> GraphSlice:
        return await self.expand([module_id], depth=depth)

    async def expand(self, module_ids: list[str], depth: int = 1) -> GraphSlice:
        nodes: set[str] = set(module_ids)
        edges: list[tuple[str, str, str]] = []
        frontier = set(module_ids)
        for _ in range(depth):
            next_frontier: set[str] = set()
            for node in frontier:
                rows = await self._store.fetchall(
                    "SELECT src, dst, edge_type FROM graph_edges WHERE src = ? OR dst = ?",
                    (node, node),
                )
                for row in rows:
                    edges.append((row["src"], row["dst"], row["edge_type"]))
                    nodes.add(row["src"])
                    nodes.add(row["dst"])
                    next_frontier.add(row["dst"])
            frontier = next_frontier
        return GraphSlice(nodes=sorted(nodes), edges=edges)

    async def modules_for_files(self, paths: list[str]) -> list[str]:
        modules: list[str] = []
        seen: set[str] = set()
        for path in paths:
            module_id = await self.find_module_for_file(path)
            if module_id and module_id not in seen:
                seen.add(module_id)
                modules.append(module_id)
        return modules

    async def find_module_for_file(self, path: str) -> str | None:
        row = await self._store.fetchone("SELECT module_id FROM files WHERE path = ?", (path,))
        return row["module_id"] if row else None

    async def decisions_affecting(self, module_ids: list[str]) -> list[DesignDecision]:
        if not module_ids:
            return []
        rows = await self._store.fetchall(
            "SELECT id, decision, rationale, affects_json, source, created_at FROM design_decisions ORDER BY created_at DESC"
        )
        decisions: list[DesignDecision] = []
        module_set = set(module_ids)
        for row in rows:
            affects = json.loads(row["affects_json"] or "[]")
            if not affects:
                continue
            if module_set.intersection(affects):
                decisions.append(
                    DesignDecision(
                        id=row["id"],
                        decision=row["decision"],
                        rationale=row["rationale"],
                        affects=affects,
                        created_at=datetime.fromisoformat(row["created_at"]),
                        source=row["source"],
                    )
                )
        return decisions

    async def upsert_edge(self, src: str, dst: str, edge_type: str) -> None:
        await self._store.execute(
            """
            INSERT INTO graph_edges (src, dst, edge_type)
            VALUES (?, ?, ?)
            ON CONFLICT(src, dst, edge_type) DO NOTHING
            """,
            (src, dst, edge_type),
        )

    async def delete_edges_for_src(self, src: str, edge_type: str) -> None:
        await self._store.execute(
            "DELETE FROM graph_edges WHERE src = ? AND edge_type = ?",
            (src, edge_type),
        )

    async def find_symbols(self, name: str, *, limit: int = 20) -> list[dict[str, str | int]]:
        rows = await self._store.fetchall(
            """
            SELECT id, name, kind, file_path, line
            FROM symbols
            WHERE name LIKE ?
            ORDER BY file_path, line
            LIMIT ?
            """,
            (f"%{name}%", limit),
        )
        return [
            {
                "id": row["id"],
                "name": row["name"],
                "kind": row["kind"],
                "file_path": row["file_path"],
                "line": row["line"],
            }
            for row in rows
        ]

    async def stats(self) -> dict[str, int]:
        modules = await self._store.fetchone("SELECT COUNT(*) AS count FROM modules")
        edges = await self._store.fetchone("SELECT COUNT(*) AS count FROM graph_edges")
        symbols = await self._store.fetchone("SELECT COUNT(*) AS count FROM symbols")
        embeddings = await self._store.fetchone("SELECT COUNT(*) AS count FROM embeddings")
        return {
            "modules": modules["count"] if modules else 0,
            "edges": edges["count"] if edges else 0,
            "symbols": symbols["count"] if symbols else 0,
            "embeddings": embeddings["count"] if embeddings else 0,
        }
