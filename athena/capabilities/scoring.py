"""Capability scoring for model routing."""

from __future__ import annotations

from athena.config.loader import ModelEntry, ModelRegistry
from athena.contracts.planning import CapabilityVector, ModelRef


class CapabilityScorer:
    def score_model(
        self,
        model: ModelRef,
        entry: ModelEntry,
        vector: CapabilityVector,
    ) -> float:
        if not vector.required:
            return 1.0
        total_weight = sum(vector.required.values())
        if total_weight <= 0:
            return 1.0
        score = 0.0
        model_caps = set(entry.capabilities)
        for capability, weight in vector.required.items():
            if capability in model_caps:
                score += weight
        return score / total_weight

    def rank_models(
        self,
        registry: ModelRegistry,
        vector: CapabilityVector,
        *,
        allowed_providers: set[str] | None = None,
        denied_providers: set[str] | None = None,
        optimize_for: str | None = None,
    ) -> list[tuple[str, ModelRef, float, ModelEntry]]:
        ranked: list[tuple[str, ModelRef, float, ModelEntry]] = []
        for model_id, entry in registry.models.items():
            if allowed_providers and entry.provider not in allowed_providers:
                continue
            if denied_providers and entry.provider in denied_providers:
                continue
            model_ref = registry.to_model_ref(model_id)
            score = self.score_model(model_ref, entry, vector)
            if score <= 0:
                continue
            ranked.append((model_id, model_ref, score, entry))
        if optimize_for == "cost":
            ranked.sort(
                key=lambda item: (
                    item[3].pricing.input_per_1m + item[3].pricing.output_per_1m,
                    -item[2],
                )
            )
        elif optimize_for == "quality":
            ranked.sort(key=lambda item: (-item[2], item[3].pricing.output_per_1m))
        else:
            ranked.sort(key=lambda item: (-item[2], item[3].pricing.input_per_1m))
        return ranked
