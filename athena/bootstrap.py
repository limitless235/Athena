"""Runtime bootstrap and dependency injection."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from athena.capabilities.profiles import AdvisorProfileRegistry
from athena.capabilities.registry import CapabilityRegistry
from athena.capabilities.scoring import CapabilityScorer
from athena.config.loader import AthenaConfig, load_capabilities, load_config
from athena.core.cache import ConsultationCache
from athena.core.capability_resolver import CapabilityResolver
from athena.core.consultation_engine import ConsultationEngine
from athena.core.context_builder import ContextBuilder
from athena.core.model_router import ModelRouter
from athena.core.response_parser import ResponseParser
from athena.core.strategy_engine import StrategyEngine
from athena.core.token_budget import TokenBudgetManager
from athena.history.store import HistoryStore
from athena.logging_config import configure_logging
from athena.memory.consultation_memory import ConsultationMemory
from athena.memory.embedding_service import EmbeddingService
from athena.memory.hybrid_retriever import HybridRetriever
from athena.memory.indexer import Indexer
from athena.memory.lore_summarizer import LoreSummarizer
from athena.memory.project_memory import ProjectMemory
from athena.memory.repository_graph import RepositoryGraph
from athena.memory.store import MemoryStore
from athena.memory.vector_store import VectorStore
from athena.prompts.composer import PromptComposer, PromptLoader
from athena.providers.anthropic import AnthropicProvider
from athena.providers.ollama import OllamaProvider
from athena.providers.openai import OpenAIProvider
from athena.providers.registry import ProviderRegistry


@dataclass
class AthenaRuntime:
    config: AthenaConfig
    engine: ConsultationEngine
    project_memory: ProjectMemory
    profile_registry: AdvisorProfileRegistry
    provider_registry: ProviderRegistry
    memory_store: MemoryStore

    async def shutdown(self) -> None:
        await self.memory_store.close()


async def create_athena_runtime(
    workspace_root: Path,
    config_paths: list[Path] | None = None,
) -> AthenaRuntime:
    configure_logging()
    config_dir = config_paths[0].parent if config_paths else None
    config = load_config(workspace_root, config_dir=config_dir)
    atomic_capabilities, capability_profiles = load_capabilities(config_dir)
    capability_registry = CapabilityRegistry(atomic_capabilities)
    profile_registry = AdvisorProfileRegistry(capability_profiles=capability_profiles)
    memory_store = MemoryStore(config.data_dir / "memory.db")
    await memory_store.initialize()
    graph = RepositoryGraph(memory_store)
    embedding_service = EmbeddingService.from_config(
        embedding_model=config.memory_config.embedding_model,
        dimensions=config.memory_config.embedding_dimensions,
    )
    vector_store = VectorStore(memory_store, embedding_service)
    indexer = Indexer(
        config.workspace_root,
        memory_store,
        graph,
        vector_store=vector_store,
        embedding_service=embedding_service,
        include_patterns=config.memory_config.include_patterns,
        exclude_dirs=set(config.memory_config.exclude_dirs),
        max_file_bytes=config.memory_config.max_file_bytes,
    )
    consultation_memory = ConsultationMemory(memory_store)
    hybrid_retriever = HybridRetriever(vector_store, graph, consultation_memory, embedding_service)
    lore_summarizer = LoreSummarizer(memory_store, consultation_memory)
    project_memory = ProjectMemory(
        memory_store,
        indexer,
        graph,
        consultation_memory,
        config.workspace_root,
        hybrid_retriever=hybrid_retriever,
        lore_summarizer=lore_summarizer,
    )
    cache = ConsultationCache(memory_store)
    strategy_engine = StrategyEngine(config.mode_registry, cache, config)
    scorer = CapabilityScorer()
    provider_registry = ProviderRegistry()
    provider_registry.register(AnthropicProvider())
    provider_registry.register(OpenAIProvider())
    provider_registry.register(OllamaProvider())
    model_router = ModelRouter(config, scorer, provider_registry, config.mode_registry)
    capability_resolver = CapabilityResolver(profile_registry, capability_registry)
    prompts_dir = Path(__file__).resolve().parent / "prompts"
    prompt_loader = PromptLoader(prompts_dir)
    prompt_composer = PromptComposer(prompt_loader, config.data_dir / "prompts")
    context_builder = ContextBuilder(
        project_memory,
        prompt_composer,
        TokenBudgetManager(),
        config.workspace_root,
    )
    engine = ConsultationEngine(
        capability_resolver=capability_resolver,
        strategy_engine=strategy_engine,
        model_router=model_router,
        context_builder=context_builder,
        response_parser=ResponseParser(),
        provider_registry=provider_registry,
        project_memory=project_memory,
        profile_registry=profile_registry,
        cache=cache,
        history_store=HistoryStore(consultation_memory),
        config=config,
    )
    return AthenaRuntime(
        config=config,
        engine=engine,
        project_memory=project_memory,
        profile_registry=profile_registry,
        provider_registry=provider_registry,
        memory_store=memory_store,
    )


def resolve_workspace_root() -> Path:
    env_root = os.environ.get("ATHENA_WORKSPACE_ROOT")
    if env_root:
        return Path(env_root).resolve()
    return Path.cwd().resolve()
