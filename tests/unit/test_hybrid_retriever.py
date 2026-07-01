"""Hybrid retriever tests."""

from __future__ import annotations

import pytest
from athena.memory.consultation_memory import ConsultationMemory
from athena.memory.embedding_service import EmbeddingService, HashLocalEmbeddingBackend
from athena.memory.hybrid_retriever import HybridRetriever
from athena.memory.repository_graph import RepositoryGraph
from athena.memory.store import MemoryStore
from athena.memory.vector_store import VectorStore


@pytest.fixture
async def retriever(tmp_path):
    store = MemoryStore(tmp_path / "hybrid.db")
    await store.initialize()
    graph = RepositoryGraph(store)
    embedding_service = EmbeddingService(HashLocalEmbeddingBackend(dimensions=16))
    vector_store = VectorStore(store, embedding_service)
    consultation_memory = ConsultationMemory(store)
    hybrid = HybridRetriever(vector_store, graph, consultation_memory, embedding_service)
    yield hybrid, graph, vector_store, embedding_service, store
    await store.close()


@pytest.mark.asyncio
async def test_retrieve_combines_vector_and_graph(retriever) -> None:
    hybrid, graph, vector_store, embedding_service, store = retriever
    await store.execute(
        "INSERT INTO files (path, module_id) VALUES (?, ?)",
        ("src/auth.py", "src"),
    )
    await graph.upsert_edge("src", "src/security.py", "IMPORTS")
    embedding = await embedding_service.embed_one("auth token validation")
    await vector_store.upsert_file_chunks(
        "src/auth.py",
        "hash",
        [(0, "def validate_token(token): pass", embedding)],
    )
    result = await hybrid.retrieve(
        query="auth token validation",
        relevant_files=["src/auth.py"],
        advisor_type="security",
    )
    assert result.embedding_hits
    assert result.relevant_subgraph is not None
    assert "src" in result.relevant_subgraph.nodes


@pytest.mark.asyncio
async def test_graph_rerank_boosts_neighbor_chunks(retriever) -> None:
    hybrid, graph, vector_store, embedding_service, store = retriever
    await store.execute("INSERT INTO files (path, module_id) VALUES (?, ?), (?, ?)", ("src/a.py", "src", "src/b.py", "src"))
    await graph.upsert_edge("src", "other", "IMPORTS")
    emb_a = await embedding_service.embed_one("alpha module")
    emb_b = await embedding_service.embed_one("beta module")
    await vector_store.upsert_file_chunks("src/a.py", "h1", [(0, "alpha", emb_a)])
    await vector_store.upsert_file_chunks("src/b.py", "h2", [(0, "beta", emb_b)])
    result = await hybrid.retrieve(query="alpha module", relevant_files=["src/a.py"])
    assert result.embedding_hits[0].file_path == "src/a.py"
