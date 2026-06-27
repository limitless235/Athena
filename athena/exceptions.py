"""Athena exception hierarchy."""

from __future__ import annotations

from typing import Any


class AthenaError(Exception):
    """Base exception for all Athena errors."""

    code: str = "athena_error"
    retryable: bool = False

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
            "retryable": self.retryable,
        }


class AdvisorNotFoundError(AthenaError):
    code = "advisor_not_found"


class BudgetExceededError(AthenaError):
    code = "budget_exceeded"


class ProviderUnavailableError(AthenaError):
    code = "provider_unavailable"
    retryable = True


class ProviderAuthError(AthenaError):
    code = "provider_auth_error"


class ConsultationTimeoutError(AthenaError):
    code = "consultation_timeout"
    retryable = True


class ContextBuildError(AthenaError):
    code = "context_build_error"


class NoEligibleModelError(AthenaError):
    code = "no_eligible_model"


class IndexError(AthenaError):
    code = "index_error"


class ConfigurationError(AthenaError):
    code = "configuration_error"


class NotImplementedYetError(AthenaError):
    """Raised by placeholder implementations before their milestone."""

    code = "not_implemented_yet"
