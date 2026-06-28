"""Vector storage and similarity search over SQLite embeddings."""

from __future__ import annotations

import math
import struct
from uuid import uuid4

from athena.contracts.memory import EmbeddingHit
from athena.memory.embedding_service import EmbeddingService
from athena.memory.store import MemoryStore


class VectorStore:
    def __init__(self, store: MemoryStore, embedding_service: EmbeddingService) -> None:
        self._store = store
        self._embedding_service = embedding_service

    @property
    def available(self) -> bool:
        return True

    async def delete_for_file(self, file_path: str) -> None:
        await self._store.execute("DELETE FROM embeddings WHERE file_path = ?", (file_path,))

    async def upsert_file_chunks(
        self,
        file_path: str,
        content_hash: str,
        chunks: list[tuple[int, str, list[float]]],
    ) -> None:
        await self.delete_for_file(file_path)
        for chunk_index, snippet, embedding in chunks:
            chunk_id = f"{file_path}:{chunk_index}:{uuid4().hex[:8]}"
            await self._store.execute(
                """
                INSERT INTO embeddings (chunk_id, file_path, chunk_index, content_hash, snippet, embedding)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk_id,
                    file_path,
                    chunk_index,
                    content_hash,
                    snippet[:2000],
                    _pack_embedding(embedding),
                ),
            )

    async def search(self, query: str, *, top_k: int = 8) -> list[EmbeddingHit]:
        if not query.strip():
            return []
        query_vector = await self._embedding_service.embed_one(query)
        rows = await self._store.fetchall(
            "SELECT file_path, chunk_index, snippet, embedding FROM embeddings"
        )
        if not rows:
            return []
        scored: list[tuple[float, EmbeddingHit]] = []
        for row in rows:
            vector = _unpack_embedding(row["embedding"])
            score = _cosine_similarity(query_vector, vector)
            scored.append(
                (
                    score,
                    EmbeddingHit(
                        file_path=row["file_path"],
                        chunk_index=row["chunk_index"],
                        score=score,
                        snippet=row["snippet"],
                    ),
                )
            )
        scored.sort(key=lambda item: item[0], reverse=True)
        return [hit for _, hit in scored[:top_k]]


def _pack_embedding(values: list[float]) -> bytes:
    return struct.pack(f"{len(values)}f", *values)


def _unpack_embedding(blob: bytes) -> list[float]:
    count = len(blob) // 4
    return list(struct.unpack(f"{count}f", blob))


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(a * a for a in left)) or 1.0
    right_norm = math.sqrt(sum(b * b for b in right)) or 1.0
    return dot / (left_norm * right_norm)
