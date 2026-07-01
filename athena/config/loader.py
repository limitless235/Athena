"""Configuration loading for Athena."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from athena.contracts.planning import ModelRef
from athena.contracts.profiles import AdvisorProfile, CapabilityProfile
from athena.exceptions import ConfigurationError
from pydantic import BaseModel, Field


class ModelPricing(BaseModel):
    input_per_1m: float = 0.0
    output_per_1m: float = 0.0


class ModelEntry(BaseModel):
    provider: str
    api_model: str
    capabilities: list[str] = Field(default_factory=list)
    pricing: ModelPricing = Field(default_factory=ModelPricing)
    max_context_tokens: int = 128000
    default_max_output: int = 4096


class ModeEntry(BaseModel):
    max_cost_usd: float = 0.5
    max_latency_ms: int = 60000
    num_advisors: int = 1
    use_cache: bool = True
    cache_ttl_seconds: int = 3600
    skip_memory_enrichment: bool = False
    parallel_execution: bool = False
    fallback_chain: list[str] = Field(default_factory=list)
    provider_allowlist: list[str] | None = None
    optimize_for: str | None = None
    prefer_capabilities: list[str] = Field(default_factory=list)
    require_local_attempt: bool = False
    privacy_redact: bool = False
    min_distinct_providers: int = 1


@dataclass
class ModelRegistry:
    models: dict[str, ModelEntry] = field(default_factory=dict)

    def to_model_ref(self, model_id: str) -> ModelRef:
        entry = self.models.get(model_id)
        if entry is None:
            raise ConfigurationError(f"Unknown model id: {model_id}")
        return ModelRef(
            provider_id=entry.provider,
            model_id=model_id,
            api_model=entry.api_model,
            capabilities=list(entry.capabilities),
        )


@dataclass
class ModeRegistry:
    modes: dict[str, ModeEntry] = field(default_factory=dict)

    def get(self, mode: str) -> ModeEntry:
        entry = self.modes.get(mode)
        if entry is None:
            raise ConfigurationError(f"Unknown consultation mode: {mode}")
        return entry


@dataclass
class MemoryConfig:
    embedding_model: str = "hash-local"
    embedding_dimensions: int = 128
    include_patterns: list[str] = field(
        default_factory=lambda: ["**/*.py", "**/*.ts", "**/*.tsx", "**/*.js", "**/*.jsx", "**/*.md"]
    )
    exclude_dirs: list[str] = field(
        default_factory=lambda: ["node_modules", ".git", ".athena", "dist", "build", ".venv", "venv"]
    )
    max_file_bytes: int = 524288


@dataclass
class AthenaConfig:
    workspace_root: Path
    data_dir: Path
    model_registry: ModelRegistry
    mode_registry: ModeRegistry
    memory_config: MemoryConfig = field(default_factory=MemoryConfig)
    default_model_id: str = "claude-architecture"


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ConfigurationError(f"Configuration file not found: {path}")
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ConfigurationError(f"Invalid YAML root in {path}")
    return data


def _package_config_dir() -> Path:
    return Path(__file__).resolve().parent


def load_model_registry(config_dir: Path | None = None) -> ModelRegistry:
    path = (config_dir or _package_config_dir()) / "models.yaml"
    data = _load_yaml(path)
    models_raw = data.get("models", {})
    models = {key: ModelEntry.model_validate(value) for key, value in models_raw.items()}
    return ModelRegistry(models=models)


def load_mode_registry(config_dir: Path | None = None) -> ModeRegistry:
    path = (config_dir or _package_config_dir()) / "modes.yaml"
    data = _load_yaml(path)
    modes_raw = data.get("modes", {})
    modes = {key: ModeEntry.model_validate(value) for key, value in modes_raw.items()}
    return ModeRegistry(modes=modes)


def load_capabilities(config_dir: Path | None = None) -> tuple[dict[str, str], dict[str, CapabilityProfile]]:
    path = (config_dir or _package_config_dir()) / "capabilities.yaml"
    data = _load_yaml(path)
    atomic = data.get("capabilities", {})
    profiles_raw = data.get("capability_profiles", {})
    profiles: dict[str, CapabilityProfile] = {}
    for key, value in profiles_raw.items():
        payload = dict(value)
        payload["id"] = key
        profiles[key] = CapabilityProfile.model_validate(payload)
    return atomic, profiles


def load_advisor_profiles(config_dir: Path | None = None) -> dict[str, AdvisorProfile]:
    path = (config_dir or _package_config_dir()) / "profiles.yaml"
    data = _load_yaml(path)
    advisors_raw = data.get("advisors", {})
    profiles: dict[str, AdvisorProfile] = {}
    for key, value in advisors_raw.items():
        payload = dict(value)
        payload["id"] = key
        profiles[key] = AdvisorProfile.model_validate(payload)
    return _resolve_extends(profiles)


def _resolve_extends(profiles: dict[str, AdvisorProfile]) -> dict[str, AdvisorProfile]:
    resolved: dict[str, AdvisorProfile] = {}
    visiting: set[str] = set()

    def resolve(profile_id: str) -> AdvisorProfile:
        if profile_id in resolved:
            return resolved[profile_id]
        if profile_id in visiting:
            raise ConfigurationError(f"Circular extends detected for advisor profile: {profile_id}")
        profile = profiles.get(profile_id)
        if profile is None:
            raise ConfigurationError(f"Unknown advisor profile: {profile_id}")
        visiting.add(profile_id)
        if profile.extends:
            parent = resolve(profile.extends)
            merged_caps = list(dict.fromkeys(parent.capability_profiles + profile.capability_profiles))
            merged_addons = list(dict.fromkeys(parent.capability_addons + profile.capability_addons))
            merged_weights = {**parent.capability_weights, **profile.capability_weights}
            default_mode = profile.default_mode or parent.default_mode
            prompt_template = profile.prompt_template or parent.prompt_template
            profile = profile.model_copy(
                update={
                    "capability_profiles": merged_caps,
                    "capability_addons": merged_addons,
                    "capability_weights": merged_weights,
                    "default_mode": default_mode,
                    "prompt_template": prompt_template,
                }
            )
        visiting.remove(profile_id)
        resolved[profile_id] = profile
        return profile

    for profile_id in profiles:
        resolve(profile_id)
    return resolved


def load_memory_config(data_dir: Path) -> MemoryConfig:
    path = data_dir / "config.yaml"
    if not path.exists():
        return MemoryConfig()
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        return MemoryConfig()
    index_cfg = data.get("index", {})
    if not isinstance(index_cfg, dict):
        index_cfg = {}
    embedding_model = data.get("embedding_model", "hash-local")
    embedding_dimensions = int(data.get("embedding_dimensions", 128))
    include_patterns = index_cfg.get("include")
    exclude_dirs = index_cfg.get("exclude")
    max_file_bytes = int(index_cfg.get("max_file_bytes", 524288))
    return MemoryConfig(
        embedding_model=str(embedding_model),
        embedding_dimensions=embedding_dimensions,
        include_patterns=list(include_patterns) if include_patterns else MemoryConfig().include_patterns,
        exclude_dirs=[item.strip("*/") for item in exclude_dirs] if exclude_dirs else MemoryConfig().exclude_dirs,
        max_file_bytes=max_file_bytes,
    )


def load_config(
    workspace_root: Path,
    *,
    config_dir: Path | None = None,
    data_dir: Path | None = None,
) -> AthenaConfig:
    root = workspace_root.resolve()
    resolved_data = (data_dir or root / ".athena").resolve()
    models = load_model_registry(config_dir)
    default_model_id = next(iter(models.models), "claude-architecture")
    return AthenaConfig(
        workspace_root=root,
        data_dir=resolved_data,
        model_registry=models,
        mode_registry=load_mode_registry(config_dir),
        memory_config=load_memory_config(resolved_data),
        default_model_id=default_model_id,
    )
