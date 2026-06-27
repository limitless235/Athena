"""Consultation engine orchestrator."""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from datetime import UTC, datetime

from athena.capabilities.profiles import AdvisorProfileRegistry
from athena.config.loader import AthenaConfig
from athena.contracts.cancellation import CancellationToken
from athena.contracts.context import ProviderRequest
from athena.contracts.memory import HistoryEntry
from athena.contracts.planning import ExecutionMetadata
from athena.contracts.requests import ConsultationRequest
from athena.contracts.results import ConsultationResult
from athena.core.cache import ConsultationCache
from athena.core.capability_resolver import CapabilityResolver
from athena.core.context_builder import ContextBuilder
from athena.core.model_router import ModelRouter
from athena.core.response_parser import ResponseParser
from athena.core.strategy_engine import StrategyEngine
from athena.exceptions import (
    BudgetExceededError,
    ConsultationTimeoutError,
    ProviderUnavailableError,
)
from athena.history.store import HistoryStore
from athena.memory.project_memory import ProjectMemory
from athena.providers.registry import ProviderRegistry


class ConsultationEngine:
    def __init__(
        self,
        capability_resolver: CapabilityResolver,
        strategy_engine: StrategyEngine,
        model_router: ModelRouter,
        context_builder: ContextBuilder,
        response_parser: ResponseParser,
        provider_registry: ProviderRegistry,
        project_memory: ProjectMemory,
        profile_registry: AdvisorProfileRegistry,
        cache: ConsultationCache,
        history_store: HistoryStore,
        *,
        config: AthenaConfig,
    ) -> None:
        self._capability_resolver = capability_resolver
        self._strategy_engine = strategy_engine
        self._model_router = model_router
        self._context_builder = context_builder
        self._response_parser = response_parser
        self._provider_registry = provider_registry
        self._project_memory = project_memory
        self._profile_registry = profile_registry
        self._cache = cache
        self._history_store = history_store
        self._config = config

    async def consult(
        self,
        request: ConsultationRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ) -> ConsultationResult:
        started = time.perf_counter()
        advisor_profile = self._profile_registry.get(request.advisor_type)
        capability_vector = self._capability_resolver.resolve(
            request.advisor_type,
            request.question,
            session_context=request.session_context,
        )
        freshness = await self._project_memory.ensure_fresh()
        execution_plan = await self._strategy_engine.plan(
            capability_vector,
            request,
            memory_freshness=freshness,
        )
        git_commit = await self._project_memory.current_commit()
        cache_key = self._strategy_engine.cache_key(request, git_commit)
        if execution_plan.use_cache:
            cached = await self._cache.get(cache_key)
            if cached is not None:
                return cached
        routing = await self._model_router.route(capability_vector, execution_plan)
        if routing.estimated_cost_usd > execution_plan.max_cost_usd:
            raise BudgetExceededError(
                "Estimated consultation cost exceeds budget",
                details={"estimated_cost_usd": routing.estimated_cost_usd},
            )
        context = await self._context_builder.build(
            request,
            advisor_profile,
            skip_memory=execution_plan.skip_memory_enrichment,
        )
        messages = ContextBuilder.to_messages(context)
        provider_responses = []
        failed_models = []
        for model in routing.selected_models:
            provider = self._provider_registry.get(model.provider_id)
            provider_request = ProviderRequest(
                model=model,
                messages=messages,
                max_tokens=self._config.model_registry.models[model.model_id].default_max_output,
                timeout_ms=execution_plan.max_latency_ms,
            )
            try:
                response = await self._execute_with_retry(
                    provider.complete,
                    provider_request,
                    execution_plan.retry_policy.max_attempts,
                    cancellation_token=cancellation_token,
                )
                provider_responses.append((model, response))
            except ProviderUnavailableError:
                failed_models.append(model)
                continue
        if not provider_responses and routing.fallback_models:
            routing = await self._model_router.route_with_fallback(
                capability_vector,
                execution_plan,
                failed_models,
            )
            model = routing.selected_models[0]
            provider = self._provider_registry.get(model.provider_id)
            provider_request = ProviderRequest(
                model=model,
                messages=messages,
                max_tokens=self._config.model_registry.models[model.model_id].default_max_output,
                timeout_ms=execution_plan.max_latency_ms,
            )
            response = await provider.complete(provider_request, cancellation_token=cancellation_token)
            provider_responses.append((model, response))
        if not provider_responses:
            raise ProviderUnavailableError("All configured providers failed for this consultation")
        parsed_list = [
            self._response_parser.parse(
                item[1].content,
                advisor_profile=advisor_profile,
                provider_response=item[1],
            )
            for item in provider_responses
        ]
        parsed = (
            self._response_parser.merge_consensus(parsed_list)
            if execution_plan.parallel_execution and len(parsed_list) > 1
            else parsed_list[0]
        )
        total_cost = sum(item[1].cost_usd for item in provider_responses)
        total_latency = int((time.perf_counter() - started) * 1000)
        if total_latency > execution_plan.max_latency_ms:
            raise ConsultationTimeoutError("Consultation exceeded max latency")
        suggested = self._capability_resolver.suggest_advisor_type(request.question, request.advisor_type)
        warnings: list[str] = []
        if not request.session_context.goal:
            warnings.append("session_context.goal was not provided")
        if freshness.commits_behind > 0:
            warnings.append(f"Project memory is {freshness.commits_behind} commits behind HEAD")
        result = ConsultationResult(
            consultation_id=request.consultation_id,
            advisor_type=request.advisor_type,
            summary=parsed.summary,
            reasoning=parsed.reasoning,
            recommendations=parsed.recommendations,
            risks=parsed.risks,
            confidence=parsed.confidence,
            next_steps=parsed.next_steps,
            suggested_advisor_type=suggested,
            memory_freshness=freshness,
            execution=ExecutionMetadata(
                mode=execution_plan.mode,
                models_used=[item[0] for item in provider_responses],
                total_cost_usd=total_cost,
                total_latency_ms=total_latency,
                cache_hit=False,
            ),
            warnings=warnings,
            cached=False,
        )
        if execution_plan.use_cache:
            await self._cache.set(cache_key, result, execution_plan.cache_ttl_seconds)
        session_hash = hashlib.sha256(
            json.dumps(request.session_context.model_dump(mode="json"), sort_keys=True).encode("utf-8")
        ).hexdigest()
        await self._history_store.append(
            HistoryEntry(
                id=request.consultation_id,
                timestamp=datetime.now(tz=UTC),
                advisor_type=request.advisor_type,
                question=request.question,
                session_context_hash=session_hash,
                result=result,
                git_commit=git_commit,
            )
        )
        return result

    async def consult_stream(
        self,
        request: ConsultationRequest,
        *,
        cancellation_token: CancellationToken | None = None,
    ):
        raise NotImplementedError("Streaming consultations are planned for a future release")

    async def _execute_with_retry(self, func, request: ProviderRequest, max_attempts: int, **kwargs):
        last_error: Exception | None = None
        for attempt in range(max_attempts):
            try:
                return await func(request, **kwargs)
            except ProviderUnavailableError as exc:
                last_error = exc
                await asyncio.sleep(0.2 * (attempt + 1))
        if last_error:
            raise last_error
        raise ProviderUnavailableError("Provider call failed")
