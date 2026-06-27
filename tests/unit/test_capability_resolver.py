from athena.capabilities.profiles import AdvisorProfileRegistry
from athena.capabilities.registry import CapabilityRegistry
from athena.config.loader import load_capabilities
from athena.core.capability_resolver import CapabilityResolver


def test_capability_resolver_expands_architecture_profile() -> None:
    atomic, profiles = load_capabilities()
    registry = AdvisorProfileRegistry(capability_profiles=profiles)
    resolver = CapabilityResolver(registry, CapabilityRegistry(atomic))
    vector = resolver.resolve("architecture", "Should we split the auth module?")
    assert vector.advisor_type == "architecture"
    assert "architecture" in vector.required
