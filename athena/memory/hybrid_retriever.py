"""Hybrid vector + graph retrieval for consultation context."""

from __future__ import annotations

from dataclasses import dataclass

from athena.contracts.memory import DesignDecision, EmbeddingHit, GraphSlice
from athena.memory.consultation_memory import ConsultationMemory
from athena.memory.embedding_service import EmbeddingService
from athena.memory.repository_graph import RepositoryGraph
from athena.memory.vector_store import VectorStore


@dataclass(frozen=True)
class RetrievalResult:
    embedding_hits: list[EmbeddingHit]
    relevant_subgraph: GraphSlice | None
    graph_decisions: list[DesignDecision]
    prior_consultations_summary: str


class HybridRetriever:
    def __init__(
        self,
        vector_store: VectorStore,
        graph: RepositoryGraph,
        consultation_memory: ConsultationMemory,
        embedding_service: EmbeddingService,
    ) -> None:
        self._vector_store = vector_store
        self._graph = graph
        self._consultation_memory = consultation_memory
        self._embedding_service = embedding_service

    async def retrieve(
        self,
        *,
        query: str | None,
        relevant_files: list[str] | None,
        advisor_type: str | None = None,
        top_k: int = 8,
        graph_depth: int = 2,
    ) -> RetrievalResult:
        hits: list[EmbeddingHit] = []
        if query:
            hits = await self._vector_store.search(query, top_k=top_k)

        seed_modules: list[str] = []
        if relevant_files:
            seed_modules = await self._graph.modules_for_files(relevant_files)

        subgraph: GraphSlice | None = None
        graph_decisions: list[DesignDecision] = []
        if seed_modules:
            subgraph = await self._graph.expand(seed_modules, depth=graph_depth)
            graph_decisions = await self._graph.decisions_affecting(seed_modules)
            if hits:
                hits = self._rerank_with_graph(hits, subgraph)

        prior = ""
        if advisor_type:
            prior = await self._consultation_memory.summarize_for_context(advisor_type)

        return RetrievalResult(
            embedding_hits=hits,
            relevant_subgraph=subgraph,
            graph_decisions=graph_decisions,
            prior_consultations_summary=prior,
        )

    def _rerank_with_graph(
        self,
        hits: list[EmbeddingHit],
        subgraph: GraphSlice,
    ) -> list[EmbeddingHit]:
        if not subgraph.nodes:
            return hits
        boosted: list[EmbeddingHit] = []
        for hit in hits:
            module_hint = hit.file_path.rsplit("/", 1)[0] or "."
            boost = 0.1 if module_hint in subgraph.nodes else 0.0
            boosted.append(
                EmbeddingHit(
                    file_path=hit.file_path,
                    chunk_index=hit.chunk_index,
                    score=hit.score + boost,
                    snippet=hit.snippet,
                )
            )
        boosted.sort(key=lambda item: item.score, reverse=True)
        return boosted
