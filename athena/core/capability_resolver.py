"""Capability resolution from advisor profiles."""

from __future__ import annotations

from athena.capabilities.profiles import AdvisorProfileRegistry
from athena.capabilities.registry import CapabilityRegistry
from athena.contracts.planning import CapabilityVector
from athena.contracts.requests import SessionContext


class CapabilityResolver:
    def __init__(
        self,
        profile_registry: AdvisorProfileRegistry,
        capability_registry: CapabilityRegistry,
    ) -> None:
        self._profiles = profile_registry
        self._capabilities = capability_registry

    def resolve(
        self,
        advisor_type: str,
        question: str,
        *,
        session_context: SessionContext | None = None,
    ) -> CapabilityVector:
        profile = self._profiles.get(advisor_type)
        required: dict[str, float] = {}
        resolved_profiles: list[str] = []
        for cp_id in profile.capability_profiles:
            cp = self._profiles.get_capability_profile(cp_id)
            resolved_profiles.append(cp_id)
            for capability in cp.capabilities:
                weight = cp.min_scores.get(capability, 0.5)
                required[capability] = max(required.get(capability, 0.0), weight)
        for capability, weight in profile.capability_weights.items():
            required[capability] = max(required.get(capability, 0.0), weight)
        return CapabilityVector(
            required=required,
            optional={},
            advisor_type=advisor_type,
            resolved_profiles=resolved_profiles,
        )

    def suggest_advisor_type(self, question: str, chosen: str) -> str | None:
        lowered = question.lower()
        mapping = {
            "security": ["auth", "password", "secret", "xss", "injection", "owasp"],
            "debugging": ["error", "exception", "stack trace", "failing test", "bug"],
            "architecture": ["module", "refactor", "boundary", "layer", "microservice"],
            "planning": ["plan", "break down", "approach", "roadmap"],
            "optimization": ["performance", "latency", "slow", "optimize"],
            "documentation": ["readme", "docs", "document"],
            "review": ["review", "correctness", "edge case"],
        }
        scores = {
            advisor: sum(1 for keyword in keywords if keyword in lowered)
            for advisor, keywords in mapping.items()
        }
        best = max(scores, key=lambda key: scores[key])
        if scores[best] > 0 and best != chosen:
            return best
        return None
