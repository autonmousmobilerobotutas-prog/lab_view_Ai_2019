"""Explicit, fail-closed bridge failures.

Every error that can originate from untrusted input carries a tuple of
human-readable diagnostics that are safe to show in the UI and to persist in a
result manifest.  None of these exceptions imply that a native VI was built.
"""
from __future__ import annotations


class BridgeError(Exception):
    """Base class for all bridge errors."""

    code = "BRIDGE_ERROR"

    def __init__(self, message: str, *, diagnostics: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.diagnostics: tuple[str, ...] = diagnostics or (f"{self.code}: {message}",)


class UnsafePathError(BridgeError):
    """A path escaped the workspace, was absolute or traversed a symlink."""

    code = "UNSAFE_PATH"


class SpecValidationError(BridgeError):
    """The declarative VI spec failed schema or semantic validation."""

    code = "SPEC_INVALID"


class JobValidationError(BridgeError):
    """A queued job manifest or result manifest is invalid or tampered with."""

    code = "JOB_MANIFEST_INVALID"


class BuildRejectedError(BridgeError):
    """A build request was rejected before anything was written to the queue."""

    code = "BUILD_REJECTED"

    def __init__(
        self,
        message: str,
        *,
        diagnostics: tuple[str, ...] = (),
        job_id: str | None = None,
    ) -> None:
        super().__init__(message, diagnostics=diagnostics)
        self.job_id = job_id


class ApprovalRequiredError(BuildRejectedError):
    """``approved=True`` was not supplied by an explicit human action."""

    code = "APPROVAL_REQUIRED"


class UnsupportedTargetError(BuildRejectedError):
    """The requested target is unknown or lacks a verified builder."""

    code = "TARGET_NOT_SUPPORTED"


class UntrustedNodeError(BuildRejectedError):
    """A node key is not present in the trusted local registry."""

    code = "UNTRUSTED_NODE"


class BuilderUnavailableError(BuildRejectedError):
    """The requested builder backend is not available on this machine."""

    code = "BUILDER_UNAVAILABLE"


class JobConflictError(BuildRejectedError):
    """A job ID is already bound to a different idempotency key."""

    code = "JOB_CONFLICT"


class JobNotFoundError(BridgeError):
    """No queued job or result exists for the requested job ID."""

    code = "JOB_NOT_FOUND"


class JobInProgressError(BridgeError):
    """A valid lease is held by another builder process."""

    code = "JOB_IN_PROGRESS"

    def __init__(
        self,
        message: str,
        *,
        job_id: str,
        diagnostics: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message, diagnostics=diagnostics)
        self.job_id = job_id


class BuildTimeoutError(BridgeError):
    """An adapter exceeded the job deadline."""

    code = "BUILD_TIMEOUT"

    def __init__(
        self,
        message: str,
        *,
        job_id: str | None = None,
        diagnostics: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message, diagnostics=diagnostics)
        self.job_id = job_id


class BuilderNotVerifiedError(BuilderUnavailableError):
    """Native generation is blocked until the Windows M0 proof is recorded."""

    code = "NATIVE_BUILDER_NOT_VERIFIED"


class QuarantineError(BridgeError):
    """Partial build artifacts could not be moved into quarantine."""

    code = "QUARANTINE_FAILED"
