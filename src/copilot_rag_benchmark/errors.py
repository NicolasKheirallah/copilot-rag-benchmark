"""Typed domain errors with stable codes for CLI, API, and storage."""

from __future__ import annotations


class BenchmarkError(Exception):
    """Base error carrying a machine-readable code and safe display message."""

    code = "BENCHMARK_ERROR"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        if code:
            self.code = code
        self.message = message

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


class ConfigError(BenchmarkError):
    code = "CONFIG_ERROR"


class DatasetValidationError(BenchmarkError):
    code = "DATASET_INVALID"

    def __init__(self, message: str, issues: list[object] | None = None) -> None:
        super().__init__(message)
        self.issues = issues or []


class NotFoundError(BenchmarkError):
    code = "NOT_FOUND"


class ConflictError(BenchmarkError):
    code = "CONFLICT"


class ProviderError(BenchmarkError):
    code = "PROVIDER_ERROR"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        retryable: bool = False,
        http_status: int | None = None,
    ) -> None:
        super().__init__(message, code=code)
        self.retryable = retryable
        self.http_status = http_status


class ProviderInputError(ProviderError):
    """The request violates a documented provider constraint."""

    code = "PROVIDER_INPUT_INVALID"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message, code=code, retryable=False)


class ProviderAuthError(ProviderError):
    code = "PROVIDER_AUTH_REQUIRED"

    def __init__(self, message: str, *, http_status: int | None = None) -> None:
        super().__init__(message, code=self.code, retryable=False, http_status=http_status)


class ProviderRateLimitError(ProviderError):
    code = "PROVIDER_RATE_LIMITED"

    def __init__(self, message: str, *, retry_after_seconds: float | None = None) -> None:
        super().__init__(message, code=self.code, retryable=True, http_status=429)
        self.retry_after_seconds = retry_after_seconds


class UnsupportedCapabilityError(ProviderError):
    code = "UNSUPPORTED_CAPABILITY"


class InvalidFilterError(ProviderError):
    code = "INVALID_FILTER"


class RunStateError(ConflictError):
    code = "RUN_STATE_INVALID"


class RunLeaseConflictError(RunStateError):
    """Another live execution owner holds the run lease; contention is not worker failure."""

    code = "RUN_LEASE_CONFLICT"
