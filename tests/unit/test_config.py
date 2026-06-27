from pathlib import Path

from athena.config.loader import load_advisor_profiles, load_config
from athena.contracts.requests import ConsultationRequest


def test_config_loads() -> None:
    config = load_config(Path("."))
    assert config.model_registry.models
    assert config.mode_registry.modes
    profiles = load_advisor_profiles()
    assert "architecture" in {profile.id for profile in profiles.values()}


def test_consultation_request_validation() -> None:
    request = ConsultationRequest(advisor_type="architecture", question="Should we split auth?")
    assert request.mode == "standard"
