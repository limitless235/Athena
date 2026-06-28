"""Vector store tests."""

from __future__ import annotations

import pytest
from athena.memory.embedding_service import EmbeddingService, HashLocalEmbeddingBackend
from athena.memory.store import MemoryStore
from athena.memory.vector_store import VectorStore


@pytest.fixture
async def vector_store(tmp_path):
    store = MemoryStore(tmp_path / "vector.db")
    await store.initialize()
    embedding_service = EmbeddingService(HashLocalEmbeddingBackend(dimensions=16))
    vector = VectorStore(store, embedding_service)
    yield vector, embedding_service, store
    await store.close()


@pytest.mark.asyncio
async def test_upsert_and_search_returns_hits(vector_store) -> None:
    vector, embedding_service, _store = vector_store
    embedding = await embedding_service.embed_one("authentication middleware")
    await vector.upsert_file_chunks(
        "src/auth.py",
        "hash1",
        [(0, "def authenticate(token): pass", embedding)],
    )
    hits = await vector.search("authentication middleware", top_k=3)
    assert hits
    assert hits[0].file_path == "src/auth.py"


@pytest.mark.asyncio
async def test_delete_for_file_removes_embeddings(vector_store) -> None:
    vector, embedding_service, store = vector_store
    embedding = await embedding_service.embed_one("helper")
    await vector.upsert_file_chunks("src/util.py", "hash2", [(0, "def helper(): pass", embedding)])
    await vector.delete_for_file("src/util.py")
    row = await store.fetchone("SELECT COUNT(*) AS count FROM embeddings")
    assert row["count"] == 0
