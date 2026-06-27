"""Advisor and capability profile registry."""

from __future__ import annotations

from athena.config.loader import load_advisor_profiles, load_capabilities
from athena.contracts.profiles import AdvisorProfile, CapabilityProfile
from athena.exceptions import AdvisorNotFoundError, ConfigurationError


class AdvisorProfileRegistry:
    def __init__(
        self,
        profiles: dict[str, AdvisorProfile] | None = None,
        capability_profiles: dict[str, CapabilityProfile] | None = None,
    ) -> None:
        if profiles is None or capability_profiles is None:
            _, loaded_profiles = load_capabilities()
            self._capability_profiles = capability_profiles or loaded_profiles
            self._profiles = profiles or load_advisor_profiles()
        else:
            self._profiles = profiles
            self._capability_profiles = capability_profiles
        self.validate()

    def get(self, advisor_type: str) -> AdvisorProfile:
        profile = self._profiles.get(advisor_type)
        if profile is None:
            valid = ", ".join(sorted(self._profiles))
            raise AdvisorNotFoundError(
                f"Unknown advisor_type '{advisor_type}'. Valid profiles: {valid}",
                details={"valid_profiles": sorted(self._profiles)},
            )
        return profile

    def list_profiles(self) -> list[AdvisorProfile]:
        return list(self._profiles.values())

    def get_capability_profile(self, profile_id: str) -> CapabilityProfile:
        profile = self._capability_profiles.get(profile_id)
        if profile is None:
            raise ConfigurationError(f"Unknown capability profile: {profile_id}")
        return profile

    def validate(self) -> list[str]:
        errors: list[str] = []
        for profile in self._profiles.values():
            for cp_id in profile.capability_profiles:
                if cp_id not in self._capability_profiles:
                    errors.append(
                        f"Advisor '{profile.id}' references unknown capability profile '{cp_id}'"
                    )
        if errors:
            raise ConfigurationError("; ".join(errors))
        return errors

    def reload(self) -> None:
        _, capability_profiles = load_capabilities()
        self._capability_profiles = capability_profiles
        self._profiles = load_advisor_profiles()
        self.validate()
