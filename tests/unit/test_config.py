from pathlib import Path

import yaml
from athena.config.loader import load_advisor_profiles, load_config, load_memory_config
from athena.contracts.requests import ConsultationRequest


def test_config_loads() -> None:
    config = load_config(Path("."))
    assert config.model_registry.models
    assert config.mode_registry.modes
    assert config.memory_config.embedding_model == "hash-local"
    profiles = load_advisor_profiles()
    assert "architecture" in {profile.id for profile in profiles.values()}


def test_memory_config_loads_from_athena_config(tmp_path: Path) -> None:
    data_dir = tmp_path / ".athena"
    data_dir.mkdir()
    (data_dir / "config.yaml").write_text(
        yaml.dump(
            {
                "embedding_model": "openai:text-embedding-3-small",
                "embedding_dimensions": 256,
                "index": {"include": ["src/**"], "exclude": ["**/node_modules/**"], "max_file_bytes": 1000},
            }
        ),
        encoding="utf-8",
    )
    memory_config = load_memory_config(data_dir)
    assert memory_config.embedding_model == "openai:text-embedding-3-small"
    assert memory_config.embedding_dimensions == 256
    assert memory_config.include_patterns == ["src/**"]
    assert memory_config.max_file_bytes == 1000


def test_consultation_request_validation() -> None:
    request = ConsultationRequest(advisor_type="architecture", question="Should we split auth?")
    assert request.mode == "standard"
