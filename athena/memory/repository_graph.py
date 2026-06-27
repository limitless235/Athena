"""Repository graph queries."""

from __future__ import annotations

from athena.contracts.memory import GraphSlice
from athena.memory.store import MemoryStore


class RepositoryGraph:
    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    async def get_module_neighbors(self, module_id: str, depth: int = 1) -> GraphSlice:
        nodes = {module_id}
        edges: list[tuple[str, str, str]] = []
        frontier = {module_id}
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

    async def find_module_for_file(self, path: str) -> str | None:
        row = await self._store.fetchone("SELECT module_id FROM files WHERE path = ?", (path,))
        return row["module_id"] if row else None

    async def upsert_edge(self, src: str, dst: str, edge_type: str) -> None:
        await self._store.execute(
            """
            INSERT INTO graph_edges (src, dst, edge_type)
            VALUES (?, ?, ?)
            ON CONFLICT(src, dst, edge_type) DO NOTHING
            """,
            (src, dst, edge_type),
        )
