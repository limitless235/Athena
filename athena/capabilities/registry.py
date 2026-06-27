"""Atomic capability registry."""

from __future__ import annotations


class CapabilityRegistry:
    def __init__(self, capabilities: dict[str, str]) -> None:
        self._capabilities = dict(capabilities)

    def list_ids(self) -> list[str]:
        return sorted(self._capabilities)

    def get_description(self, capability_id: str) -> str | None:
        return self._capabilities.get(capability_id)

    def exists(self, capability_id: str) -> bool:
        return capability_id in self._capabilities
