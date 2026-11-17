"""Versioned job and result envelopes for the file-based bridge protocol.

The on-disk format is intentionally strict.  A malformed or tampered manifest
must fail closed instead of being coerced into a build.  Every path in a
manifest is relative to the workspace and validated again by the queue.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Mapping

from .errors import JobValidationError, UnsafePathError
from .ids import validate_job_id
from .paths import normalize_relative
from .registry import REGISTRY_REVISION

PROTOCOL_VERSION = "1.0"
ACTION_GENERATE_VI = "generate_vi"
DEFAULT_TIMEOUT_SECONDS = 60.0
MAX_TIMEOUT_SECONDS = 600.0
BACKENDS = ("mock", "native")
RESULT_BACKENDS = ("mock", "native", "unknown")
BUILDER_REVISION = "bridge-0.1.0"
MAX_DIAGNOSTICS = 50
MAX_DIAGNOSTIC_LENGTH = 2000
MAX_ARTIFACTS = 50

FINAL_STATES = frozenset({"mock_only", "completed", "failed", "blocked", "cancelled"})
IN_PROGRESS_STATES = frozenset({"queued", "building"})
ALL_STATES = FINAL_STATES | IN_PROGRESS_STATES

VALIDATION_ORDER = (
    "NONE",
    "SPEC_VALID",
    "BUILT",
    "LABVIEW_LOADABLE",
    "RUNNABLE",
    "FUNCTIONALLY_TESTED",
    "HARDWARE_VALIDATED",
)
VALIDATION_LEVELS = frozenset(VALIDATION_ORDER)
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _fail(code: str, detail: str) -> None:
    raise JobValidationError(detail, diagnostics=(f"{code}: {detail}",))


def _require_mapping(value: Any, what: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail("INVALID_TYPE", f"{what} must be a JSON object")
    return value


def _require_exact_keys(
    value: Mapping[str, Any],
    required: tuple[str, ...],
    optional: tuple[str, ...] = (),
) -> None:
    missing = [key for key in required if key not in value]
    if missing:
        _fail("MISSING_FIELDS", f"missing required fields: {', '.join(missing)}")
    unknown = sorted(set(value) - set(required) - set(optional))
    if unknown:
        _fail("UNKNOWN_FIELDS", f"unknown fields are not accepted: {', '.join(unknown)}")


def _require_str(value: Any, what: str, *, max_length: int = 512) -> str:
    if not isinstance(value, str) or not value or len(value) > max_length:
        _fail("INVALID_TYPE", f"{what} must be a non-empty string <= {max_length} chars")
    return value


def _require_bool(value: Any, what: str) -> bool:
    if not isinstance(value, bool):
        _fail("INVALID_TYPE", f"{what} must be a JSON boolean")
    return value


def _require_number(value: Any, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail("INVALID_TYPE", f"{what} must be a number")
    number = float(value)
    if not math.isfinite(number):
        _fail("INVALID_TYPE", f"{what} must be finite")
    return number


def _require_sha256(value: Any, what: str) -> str:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        _fail("INVALID_HASH", f"{what} must be 64 lowercase hex characters")
    return value


def _require_string_list(
    value: Any,
    what: str,
    *,
    max_items: int,
    max_length: int,
) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) > max_items:
        _fail("INVALID_TYPE", f"{what} must be a list with at most {max_items} items")
    result: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str):
            _fail("INVALID_TYPE", f"{what}[{index}] must be a string")
        if len(item) > max_length:
            _fail("INVALID_TYPE", f"{what}[{index}] exceeds {max_length} chars")
        result.append(item)
    return tuple(result)


@dataclass(frozen=True, slots=True)
class JobEnvelope:
    job_id: str
    action: str
    approved: bool
    requested_target: str
    spec_relative_path: str
    registry_revision: str
    spec_sha256: str
    idempotency_key: str
    created_at: str
    backend: str
    builder_revision: str
    timeout_seconds: float
    protocol_version: str = PROTOCOL_VERSION

    REQUIRED = (
        "protocol_version",
        "job_id",
        "action",
        "approved",
        "requested_target",
        "spec_relative_path",
        "registry_revision",
        "spec_sha256",
        "idempotency_key",
        "created_at",
        "backend",
        "builder_revision",
        "timeout_seconds",
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "protocol_version": self.protocol_version,
            "job_id": self.job_id,
            "action": self.action,
            "approved": self.approved,
            "requested_target": self.requested_target,
            "spec_relative_path": self.spec_relative_path,
            "registry_revision": self.registry_revision,
            "spec_sha256": self.spec_sha256,
            "idempotency_key": self.idempotency_key,
            "created_at": self.created_at,
            "backend": self.backend,
            "builder_revision": self.builder_revision,
            "timeout_seconds": self.timeout_seconds,
        }

    @classmethod
    def from_dict(cls, value: Any) -> "JobEnvelope":
        data = _require_mapping(value, "job manifest")
        _require_exact_keys(data, cls.REQUIRED)
        if data["protocol_version"] != PROTOCOL_VERSION:
            _fail(
                "UNSUPPORTED_PROTOCOL",
                f"protocol_version must be '{PROTOCOL_VERSION}'",
            )
        try:
            job_id = validate_job_id(data["job_id"])
        except UnsafePathError as exc:
            _fail("INVALID_JOB_ID", str(exc))
        if data["action"] != ACTION_GENERATE_VI:
            _fail("UNKNOWN_ACTION", f"action must be '{ACTION_GENERATE_VI}'")
        approved = _require_bool(data["approved"], "approved")
        requested_target = _require_str(data["requested_target"], "requested_target", max_length=32)
        if requested_target not in ("host", "myrio_rt"):
            _fail("INVALID_TARGET", "requested_target must be 'host' or 'myrio_rt'")
        spec_relative_path = _require_str(data["spec_relative_path"], "spec_relative_path")
        if spec_relative_path != f"requests/{job_id}/spec.json":
            _fail(
                "SPEC_PATH_MISMATCH",
                "spec_relative_path must be exactly requests/<job_id>/spec.json",
            )
        try:
            normalize_relative(spec_relative_path)
        except UnsafePathError as exc:
            _fail("UNSAFE_SPEC_PATH", str(exc))
        registry_revision = _require_str(data["registry_revision"], "registry_revision", max_length=80)
        spec_sha256 = _require_sha256(data["spec_sha256"], "spec_sha256")
        idempotency_key = _require_sha256(data["idempotency_key"], "idempotency_key")
        created_at = _require_str(data["created_at"], "created_at", max_length=64)
        backend = _require_str(data["backend"], "backend", max_length=16)
        if backend not in BACKENDS:
            _fail("INVALID_BACKEND", f"backend must be one of {list(BACKENDS)}")
        builder_revision = _require_str(data["builder_revision"], "builder_revision", max_length=80)
        timeout_seconds = _require_number(data["timeout_seconds"], "timeout_seconds")
        if not 0 < timeout_seconds <= MAX_TIMEOUT_SECONDS:
            _fail(
                "INVALID_TIMEOUT",
                f"timeout_seconds must be > 0 and <= {MAX_TIMEOUT_SECONDS}",
            )
        envelope = cls(
            job_id=job_id,
            action=ACTION_GENERATE_VI,
            approved=approved,
            requested_target=requested_target,
            spec_relative_path=spec_relative_path,
            registry_revision=registry_revision,
            spec_sha256=spec_sha256,
            idempotency_key=idempotency_key,
            created_at=created_at,
            backend=backend,
            builder_revision=builder_revision,
            timeout_seconds=timeout_seconds,
        )
        if envelope.registry_revision != REGISTRY_REVISION:
            # A different registry cannot be silently interpreted with v1 ports.
            _fail(
                "UNKNOWN_REGISTRY_REVISION",
                f"registry_revision '{envelope.registry_revision}' is not "
                f"'{REGISTRY_REVISION}'",
            )
        return envelope

    def require_approved(self) -> None:
        if not self.approved:
            _fail(
                "APPROVAL_REQUIRED",
                "the persisted job manifest is not approved; refusing to build",
            )


@dataclass(frozen=True, slots=True)
class ResultEnvelope:
    job_id: str
    state: str
    validation_level: str
    artifacts: tuple[str, ...]
    diagnostics: tuple[str, ...]
    backend: str
    builder_revision: str
    spec_sha256: str | None
    created_at: str
    finished_at: str
    duration_seconds: float
    mock_only: bool
    native_builder_invoked: bool
    error_code: str | None = None
    protocol_version: str = PROTOCOL_VERSION

    REQUIRED = (
        "protocol_version",
        "job_id",
        "state",
        "validation_level",
        "artifacts",
        "diagnostics",
        "backend",
        "builder_revision",
        "spec_sha256",
        "created_at",
        "finished_at",
        "duration_seconds",
        "mock_only",
        "native_builder_invoked",
        "error_code",
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "protocol_version": self.protocol_version,
            "job_id": self.job_id,
            "state": self.state,
            "validation_level": self.validation_level,
            "artifacts": list(self.artifacts),
            "diagnostics": list(self.diagnostics),
            "backend": self.backend,
            "builder_revision": self.builder_revision,
            "spec_sha256": self.spec_sha256,
            "created_at": self.created_at,
            "finished_at": self.finished_at,
            "duration_seconds": self.duration_seconds,
            "mock_only": self.mock_only,
            "native_builder_invoked": self.native_builder_invoked,
            "error_code": self.error_code,
        }

    @classmethod
    def from_dict(cls, value: Any) -> "ResultEnvelope":
        data = _require_mapping(value, "result manifest")
        _require_exact_keys(data, cls.REQUIRED)
        if data["protocol_version"] != PROTOCOL_VERSION:
            _fail("UNSUPPORTED_PROTOCOL", "unsupported result protocol_version")
        try:
            job_id = validate_job_id(data["job_id"])
        except UnsafePathError as exc:
            _fail("INVALID_JOB_ID", str(exc))
        state = _require_str(data["state"], "state", max_length=32)
        if state not in FINAL_STATES:
            _fail("INVALID_STATE", f"result state must be one of {sorted(FINAL_STATES)}")
        validation_level = _require_str(
            data["validation_level"], "validation_level", max_length=32
        )
        if validation_level not in VALIDATION_LEVELS:
            _fail("INVALID_VALIDATION_LEVEL", "unknown validation_level")
        if validation_level != validation_level.upper():
            _fail("INVALID_VALIDATION_LEVEL", "validation_level must be uppercase")
        artifacts = _require_string_list(
            data["artifacts"], "artifacts", max_items=MAX_ARTIFACTS, max_length=512
        )
        for artifact in artifacts:
            try:
                normalize_relative(artifact)
            except UnsafePathError as exc:
                _fail("UNSAFE_ARTIFACT_PATH", str(exc))
        if len(set(artifacts)) != len(artifacts):
            _fail("DUPLICATE_ARTIFACT", "artifacts must be unique")
        diagnostics = _require_string_list(
            data["diagnostics"],
            "diagnostics",
            max_items=MAX_DIAGNOSTICS,
            max_length=MAX_DIAGNOSTIC_LENGTH,
        )
        backend = _require_str(data["backend"], "backend", max_length=16)
        if backend not in RESULT_BACKENDS:
            _fail("INVALID_BACKEND", f"result backend must be one of {list(RESULT_BACKENDS)}")
        builder_revision = _require_str(data["builder_revision"], "builder_revision", max_length=80)
        spec_sha256_value = data["spec_sha256"]
        if spec_sha256_value is not None:
            spec_sha256_value = _require_sha256(spec_sha256_value, "spec_sha256")
        created_at = _require_str(data["created_at"], "created_at", max_length=64)
        finished_at = _require_str(data["finished_at"], "finished_at", max_length=64)
        duration_seconds = _require_number(data["duration_seconds"], "duration_seconds")
        if duration_seconds < 0:
            _fail("INVALID_DURATION", "duration_seconds must not be negative")
        mock_only = _require_bool(data["mock_only"], "mock_only")
        native_builder_invoked = _require_bool(
            data["native_builder_invoked"], "native_builder_invoked"
        )
        error_code_value = data["error_code"]
        if error_code_value is not None:
            error_code_value = _require_str(error_code_value, "error_code", max_length=80)

        if mock_only != (state == "mock_only"):
            _fail("INCONSISTENT_STATE", "mock_only must be true exactly when state is mock_only")
        if mock_only and backend != "mock":
            _fail("INCONSISTENT_BACKEND", "a mock_only result must use the mock backend")
        if mock_only and native_builder_invoked:
            _fail(
                "FALSE_NATIVE_CLAIM",
                "a mock_only result cannot claim that a native builder was invoked",
            )
        if backend == "mock" and state == "completed":
            _fail("FALSE_NATIVE_CLAIM", "the mock backend can never report completed")
        if any(artifact.lower().endswith(".vi") for artifact in artifacts) and mock_only:
            _fail(
                "FABRICATED_VI_ARTIFACT",
                "a mock_only result must never list a .vi artifact",
            )
        if state == "completed" and VALIDATION_ORDER.index(validation_level) < VALIDATION_ORDER.index(
            "BUILT"
        ):
            _fail(
                "MISSING_VALIDATION_EVIDENCE",
                "completed requires at least BUILT validation evidence",
            )
        if (
            state == "completed"
            and backend == "native"
            and not any(artifact.lower().endswith(".vi") for artifact in artifacts)
        ):
            _fail(
                "MISSING_VI_ARTIFACT",
                "a completed native result must list at least one generated .vi",
            )

        return cls(
            job_id=job_id,
            state=state,
            validation_level=validation_level,
            artifacts=artifacts,
            diagnostics=diagnostics,
            backend=backend,
            builder_revision=builder_revision,
            spec_sha256=spec_sha256_value,
            created_at=created_at,
            finished_at=finished_at,
            duration_seconds=duration_seconds,
            mock_only=mock_only,
            native_builder_invoked=native_builder_invoked,
            error_code=error_code_value,
        )


@dataclass(frozen=True, slots=True)
class JobStatus:
    job_id: str
    state: str
    updated_at: str
    attempts: int
    diagnostics: tuple[str, ...] = ()
    protocol_version: str = PROTOCOL_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "protocol_version": self.protocol_version,
            "job_id": self.job_id,
            "state": self.state,
            "updated_at": self.updated_at,
            "attempts": self.attempts,
            "diagnostics": list(self.diagnostics),
        }

    @classmethod
    def from_dict(cls, value: Any) -> "JobStatus":
        data = _require_mapping(value, "status manifest")
        _require_exact_keys(
            data,
            ("protocol_version", "job_id", "state", "updated_at", "attempts", "diagnostics"),
        )
        if data["protocol_version"] != PROTOCOL_VERSION:
            _fail("UNSUPPORTED_PROTOCOL", "unsupported status protocol_version")
        try:
            job_id = validate_job_id(data["job_id"])
        except UnsafePathError as exc:
            _fail("INVALID_JOB_ID", str(exc))
        state = _require_str(data["state"], "state", max_length=32)
        if state not in ALL_STATES:
            _fail("INVALID_STATE", "unknown job status state")
        updated_at = _require_str(data["updated_at"], "updated_at", max_length=64)
        attempts = data["attempts"]
        if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts < 0:
            _fail("INVALID_ATTEMPTS", "attempts must be a non-negative integer")
        diagnostics = _require_string_list(
            data["diagnostics"],
            "diagnostics",
            max_items=MAX_DIAGNOSTICS,
            max_length=MAX_DIAGNOSTIC_LENGTH,
        )
        return cls(
            job_id=job_id,
            state=state,
            updated_at=updated_at,
            attempts=attempts,
            diagnostics=diagnostics,
        )

    @property
    def is_final(self) -> bool:
        return self.state in FINAL_STATES


def rejected_result(
    *,
    job_id: str,
    diagnostics: tuple[str, ...],
    now_iso: str,
    backend: str = "mock",
) -> ResultEnvelope:
    """A not-persisted, explicitly blocked result for a pre-queue rejection."""

    return ResultEnvelope(
        job_id=job_id,
        state="blocked",
        validation_level="NONE",
        artifacts=(),
        diagnostics=diagnostics[:MAX_DIAGNOSTICS],
        backend=backend if backend in RESULT_BACKENDS else "unknown",
        builder_revision=BUILDER_REVISION,
        spec_sha256=None,
        created_at=now_iso,
        finished_at=now_iso,
        duration_seconds=0.0,
        mock_only=False,
        native_builder_invoked=False,
        error_code="BUILD_REJECTED",
    )
