"""Capability resolver tests."""

from __future__ import annotations

import pytest
from athena.capabilities.profiles import AdvisorProfileRegistry
from athena.capabilities.registry import CapabilityRegistry
from athena.config.loader import load_capabilities
from athena.core.capability_resolver import CapabilityResolver
from athena.exceptions import AdvisorNotFoundError


def test_capability_resolver_expands_architecture_profile() -> None:
    atomic, profiles = load_capabilities()
    registry = AdvisorProfileRegistry(capability_profiles=profiles)
    resolver = CapabilityResolver(registry, CapabilityRegistry(atomic))
    vector = resolver.resolve("architecture", "Should we split the auth module?")
    assert vector.advisor_type == "architecture"
    assert "architecture" in vector.required


def test_invalid_advisor_type_raises() -> None:
    atomic, profiles = load_capabilities()
    registry = AdvisorProfileRegistry(capability_profiles=profiles)
    resolver = CapabilityResolver(registry, CapabilityRegistry(atomic))
    with pytest.raises(AdvisorNotFoundError):
        resolver.resolve("not-a-real-advisor", "Question?")


def test_suggest_advisor_type_for_security_question() -> None:
    atomic, profiles = load_capabilities()
    registry = AdvisorProfileRegistry(capability_profiles=profiles)
    resolver = CapabilityResolver(registry, CapabilityRegistry(atomic))
    suggestion = resolver.suggest_advisor_type(
        "We need to review auth password handling and secret storage",
        chosen="architecture",
    )
    assert suggestion == "security"


def test_suggest_advisor_type_returns_none_when_aligned() -> None:
    atomic, profiles = load_capabilities()
    registry = AdvisorProfileRegistry(capability_profiles=profiles)
    resolver = CapabilityResolver(registry, CapabilityRegistry(atomic))
    suggestion = resolver.suggest_advisor_type(
        "Should we split the auth module boundary?",
        chosen="architecture",
    )
    assert suggestion in {None, "architecture"}
