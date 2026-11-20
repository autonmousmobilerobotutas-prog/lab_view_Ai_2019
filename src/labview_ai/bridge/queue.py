"""Durable, idempotent job queue for the file-based LabVIEW bridge.

The queue writes an approved spec and manifest atomically, executes exactly one
adapter while holding a per-job lease, and publishes an immutable result.  It
never infers native success from file existence, never accepts a ``.vi`` from a
non-native adapter, and quarantines partial work instead of publishing it.
"""
from __future__ import annotations

import os
import shutil
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .adapter import AdapterResult, BuilderAdapter, JobContext
from .diagnostics import DiagnosticLog, clean_diagnostics, redact_text
from .errors import (
    ApprovalRequiredError,
    BridgeError,
    BuilderUnavailableError,
    BuildRejectedError,
    BuildTimeoutError,
    JobConflictError,
    JobInProgressError,
    JobNotFoundError,
    JobValidationError,
    SpecValidationError,
    UnsafePathError,
    UntrustedNodeError,
)
from .ids import new_job_id, validate_job_id
from .manifests import (
    ACTION_GENERATE_VI,
    BUILDER_REVISION,
    DEFAULT_TIMEOUT_SECONDS,
    FINAL_STATES,
    MAX_DIAGNOSTICS,
    JobEnvelope,
    JobStatus,
    ResultEnvelope,
    rejected_result,
)
from .native_adapter import native_add_supported
from .paths import WorkspaceLayout, normalize_relative
from .registry import REGISTRY_REVISION
from .spec import SpecValidation, target_support, validate_spec
from .util import (
    Clock,
    canonical_json_bytes,
    exception_summary,
    sha256_hex,
    sha256_json,
    system_clock,
)

LEASE_TTL_SECONDS = 300.0
LEASE_GRACE_SECONDS = 60.0
MAX_LEASE_RENEW_INTERVAL_SECONDS = 30.0
MIN_LEASE_RENEW_INTERVAL_SECONDS = 1.0
MAX_ARTIFACTS = 50


@dataclass(frozen=True, slots=True)
class EnqueuedJob:
    job_id: str
    envelope: JobEnvelope | None
    validation: SpecValidation | None
    replayed: bool
    existing_result: ResultEnvelope | None = None


class JobQueue:
    def __init__(
        self,
        layout: WorkspaceLayout,
        adapter: BuilderAdapter,
        *,
        clock: Clock | None = None,
        lease_ttl_seconds: float = LEASE_TTL_SECONDS,
        lease_renew_interval_seconds: float | None = None,
        schema_path: Path | None = None,
    ) -> None:
        if lease_ttl_seconds <= 0:
            raise ValueError("lease_ttl_seconds must be positive")
        if lease_renew_interval_seconds is not None and lease_renew_interval_seconds <= 0:
            raise ValueError("lease_renew_interval_seconds must be positive")
        self.layout = layout
        self.adapter = adapter
        self.clock = clock or system_clock
        self.lease_ttl_seconds = float(lease_ttl_seconds)
        self.lease_renew_interval_seconds = (
            float(lease_renew_interval_seconds)
            if lease_renew_interval_seconds is not None
            else None
        )
        self.schema_path = schema_path

    # --------------------------------------------------------------- submit
    def submit(
        self,
        spec: Mapping[str, Any],
        *,
        approved: bool,
        target: str | None = None,
        job_id: str | None = None,
        backend: str = "mock",
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> ResultEnvelope:
        backend_for_result = backend if backend in ("mock", "native") else "unknown"
        try:
            enqueued = self.enqueue(
                spec,
                approved=approved,
                target=target,
                job_id=job_id,
                backend=backend,
                timeout_seconds=timeout_seconds,
            )
        except BridgeError as exc:
            return rejected_result(
                job_id=_safe_job_id(getattr(exc, "job_id", None)),
                diagnostics=clean_diagnostics(exc.diagnostics),
                now_iso=self.clock.now_iso(),
                backend=backend_for_result,
            )

        if enqueued.existing_result is not None:
            self._log(
                enqueued.job_id,
                "job_replayed",
                state=enqueued.existing_result.state,
                idempotent=True,
            )
            return enqueued.existing_result

        return self.run(enqueued.job_id)

    def enqueue(
        self,
        spec: Mapping[str, Any],
        *,
        approved: bool,
        target: str | None = None,
        job_id: str | None = None,
        backend: str = "mock",
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> EnqueuedJob:
        if approved is not True:
            raise ApprovalRequiredError(
                "explicit human approval is required before a job may be queued",
                diagnostics=(
                    "APPROVAL_REQUIRED: BuilderPort.build requires approved=True from "
                    "an explicit human action; nothing was queued",
                ),
                job_id=_safe_job_id(job_id, allow_none=True),
            )
        if backend not in ("mock", "native"):
            raise BuildRejectedError(
                f"unknown backend '{backend}'",
                diagnostics=(f"UNKNOWN_BACKEND: '{backend}' is not a bridge backend",),
                job_id=_safe_job_id(job_id, allow_none=True),
            )
        if backend != self.adapter.name:
            raise BuilderUnavailableError(
                "configured adapter does not match the requested backend",
                diagnostics=(
                    f"ADAPTER_MISMATCH: requested '{backend}' but the queue holds "
                    f"'{self.adapter.name}'",
                ),
                job_id=_safe_job_id(job_id, allow_none=True),
            )
        timeout = _validated_timeout(timeout_seconds, job_id=job_id)

        validation = validate_spec(spec, schema_path=self.schema_path)
        if not validation.ok:
            diagnostics = tuple(validation.diagnostics)
            raw_target: object = None
            if isinstance(spec, Mapping):
                vi_value = spec.get("vi")
                if isinstance(vi_value, Mapping):
                    raw_target = vi_value.get("target")
            if isinstance(raw_target, str):
                supported_target, target_reason = target_support(raw_target)
                if not supported_target and target_reason not in diagnostics:
                    diagnostics += (target_reason,)
            raise SpecValidationError(
                "VI spec rejected before queueing", diagnostics=diagnostics
            )

        requested_target = target or validation.target
        if not isinstance(requested_target, str):
            raise BuildRejectedError(
                "target is required",
                diagnostics=("TARGET_MISSING: a requested target is required",),
                job_id=_safe_job_id(job_id, allow_none=True),
            )
        supported, reason = target_support(requested_target)
        if not supported:
            raise BuildRejectedError(
                "target is not supported", diagnostics=(reason,), job_id=_safe_job_id(job_id)
            )
        if requested_target != validation.target:
            raise BuildRejectedError(
                "manifest target does not match the spec target",
                diagnostics=(
                    f"TARGET_MISMATCH: requested '{requested_target}' but the spec "
                    f"declares '{validation.target}'",
                ),
                job_id=_safe_job_id(job_id, allow_none=True),
            )

        if backend == "native":
            available, diagnostics = self.adapter.available()
            if not available:
                raise BuilderUnavailableError(
                    "the native LabVIEW 2019 builder is not available",
                    diagnostics=diagnostics,
                    job_id=_safe_job_id(job_id, allow_none=True),
                )
            if not native_add_supported(validation):
                raise UntrustedNodeError(
                    "spec is outside the native host Add subset",
                    diagnostics=("NATIVE_SCOPE_UNSUPPORTED: use a single host DBL Add graph",),
                    job_id=_safe_job_id(job_id, allow_none=True),
                )
            if validation.unverified_native_nodes:
                raise UntrustedNodeError(
                    "one or more nodes are not verified for native generation",
                    diagnostics=tuple(
                        f"NATIVE_NODE_NOT_VERIFIED: node '{node_id}' is not verified for "
                        "native generation; native build blocked"
                        for node_id in validation.unverified_native_nodes
                    ),
                    job_id=_safe_job_id(job_id, allow_none=True),
                )

        idempotency_key = _idempotency_key(
            validation=validation, target=requested_target, backend=backend
        )

        if job_id is not None:
            try:
                job_id = validate_job_id(job_id)
            except UnsafePathError as exc:
                raise BuildRejectedError(
                    "job ID is not a canonical UUID",
                    diagnostics=(f"INVALID_JOB_ID: {exc}",),
                    job_id=None,
                ) from exc
            existing = self.layout.path_for(f"requests/{job_id}/job.json")
            if existing.exists():
                return self._replay(job_id, idempotency_key)
            request_dir = self.layout.path_for(f"requests/{job_id}")
            if request_dir.exists():
                raise JobConflictError(
                    "a partial request directory already occupies this job ID",
                    diagnostics=(
                        "JOB_DIRECTORY_OCCUPIED: requests/<job_id> exists without a "
                        "valid job.json; refusing to overwrite it",
                    ),
                    job_id=job_id,
                )
        else:
            replay = self._lookup_index(idempotency_key)
            if replay is not None:
                return self._replay(replay, idempotency_key)
            job_id = new_job_id()
            race = self._reserve_index(idempotency_key, job_id)
            if race is not None:
                return self._replay(race, idempotency_key)

        envelope = JobEnvelope(
            job_id=job_id,
            action=ACTION_GENERATE_VI,
            approved=True,
            requested_target=requested_target,
            spec_relative_path=f"requests/{job_id}/spec.json",
            registry_revision=REGISTRY_REVISION,
            spec_sha256=validation.sha256 or "",
            idempotency_key=idempotency_key,
            created_at=self.clock.now_iso(),
            backend=backend,
            builder_revision=BUILDER_REVISION,
            timeout_seconds=timeout,
        )

        try:
            self.layout.ensure_dir(f"requests/{job_id}")
            self.layout.write_json(
                envelope.spec_relative_path, validation.spec, replace=False
            )
            self.layout.write_json(
                f"requests/{job_id}/job.json", envelope.to_dict(), replace=False
            )
            self.layout.write_json(
                f"requests/{job_id}/status.json",
                JobStatus(
                    job_id=job_id,
                    state="queued",
                    updated_at=self.clock.now_iso(),
                    attempts=0,
                    diagnostics=(),
                ).to_dict(),
                replace=False,
            )
        except FileExistsError as exc:
            raise JobConflictError(
                "a concurrent writer created the same job; refusing to overwrite",
                diagnostics=("JOB_WRITE_CONFLICT: atomic no-clobber write failed",),
                job_id=job_id,
            ) from exc
        except (BridgeError, OSError) as exc:
            self._remove_own_index(idempotency_key, job_id)
            raise JobConflictError(
                "failed to persist the job atomically",
                diagnostics=(
                    f"JOB_WRITE_FAILED: {exception_summary(exc)}; no job was confirmed",
                ),
                job_id=job_id,
            ) from exc

        self._log(
            job_id,
            "job_enqueued",
            backend=backend,
            target=requested_target,
            spec_sha256=validation.sha256,
            registry_revision=REGISTRY_REVISION,
        )
        return EnqueuedJob(
            job_id=job_id,
            envelope=envelope,
            validation=validation,
            replayed=False,
        )

    # ------------------------------------------------------------------- run
    def run(self, job_id: str) -> ResultEnvelope:
        job_id = validate_job_id(job_id)
        existing = self.result(job_id)
        if existing is not None:
            self._sync_status(existing)
            return existing

        envelope, validation = self.load_queued(job_id)
        lease_seconds = self._lease_duration(envelope.timeout_seconds)
        lease_token = self._acquire_lease(job_id, lease_seconds)
        if lease_token is None:
            raise JobInProgressError(
                "another builder holds a valid lease for this job",
                job_id=job_id,
                diagnostics=(
                    "JOB_IN_PROGRESS: a live lease exists; this job was not executed "
                    "twice",
                ),
            )

        renewer = _LeaseRenewer(
            self,
            job_id,
            lease_token,
            lease_seconds,
            interval_seconds=self._lease_renew_interval(lease_seconds),
        )
        attempts = self._attempts(job_id) + 1
        log = DiagnosticLog(self.layout.log_path(job_id))
        try:
            renewer.start()
            self._write_status(job_id, "building", attempts, ())
            self._log(
                job_id,
                "job_started",
                attempt=attempts,
                backend=envelope.backend,
                timeout_seconds=envelope.timeout_seconds,
                registry_revision=envelope.registry_revision,
            )
            started = self.clock.monotonic()
            try:
                self.layout.ensure_dir(f"logs/{job_id}")
            except (BridgeError, OSError):
                pass
            context = JobContext(
                layout=self.layout,
                job_id=job_id,
                envelope=envelope,
                spec=validation.spec or {},
                spec_sha256=envelope.spec_sha256,
                log=log,
            )

            adapter_result: AdapterResult | None = None
            failure: AdapterResult | None = None
            try:
                adapter_result = self.adapter.build(
                    context, timeout_seconds=envelope.timeout_seconds
                )
            except BuildTimeoutError as exc:
                failure = AdapterResult(
                    state="failed",
                    diagnostics=exc.diagnostics,
                    error_code="BUILD_TIMEOUT",
                )
            except BridgeError as exc:
                failure = AdapterResult(
                    state="failed",
                    diagnostics=exc.diagnostics,
                    error_code=exc.code,
                )
            except Exception as exc:  # adapter boundary: never leak a traceback
                failure = AdapterResult(
                    state="failed",
                    diagnostics=(
                        "BUILD_INTERNAL_ERROR: the adapter raised an unexpected "
                        "exception; no success is claimed.",
                        f"BUILD_INTERNAL_ERROR_TYPE: {exception_summary(exc)}",
                    ),
                    error_code="BUILD_INTERNAL_ERROR",
                )

            elapsed = max(0.0, self.clock.monotonic() - started)
            if elapsed > envelope.timeout_seconds:
                failure = AdapterResult(
                    state="failed",
                    diagnostics=(
                        f"BUILD_TIMEOUT: adapter elapsed {elapsed:.3f}s exceeded the "
                        f"{envelope.timeout_seconds:.3f}s deadline; any result was "
                        "discarded",
                    ),
                    error_code="BUILD_TIMEOUT",
                )
                adapter_result = None

            if failure is None and adapter_result is not None:
                adapter_result, problems = self._sanitize_adapter_result(
                    job_id, validation, adapter_result
                )
                if problems:
                    failure = AdapterResult(
                        state="failed",
                        diagnostics=problems,
                        error_code="ADAPTER_RESULT_REJECTED",
                    )
                    adapter_result = None

            if adapter_result is None:
                state = "failed"
                validation_level = "NONE"
                artifacts: tuple[str, ...] = ()
                diagnostics = clean_diagnostics(
                    (failure.diagnostics if failure else ("BUILD_FAILED: no adapter result",))
                )
                error_code = failure.error_code if failure else "BUILD_FAILED"
                native_invoked = False
            else:
                state = adapter_result.state
                validation_level = adapter_result.validation_level
                artifacts = adapter_result.artifacts
                diagnostics = clean_diagnostics(adapter_result.diagnostics)
                error_code = adapter_result.error_code
                metadata = (
                    adapter_result.metadata
                    if isinstance(adapter_result.metadata, Mapping)
                    else {}
                )
                native_invoked = bool(metadata.get("native_builder_invoked"))

            if state != "completed":
                quarantined, problems = self._quarantine_dirs(
                    job_id, ("staging", "generated"), "not_published"
                )
                if quarantined:
                    diagnostics += tuple(
                        f"ARTIFACTS_QUARANTINED: {item}" for item in quarantined
                    )
                diagnostics += problems
                if artifacts and state in ("failed", "blocked", "cancelled"):
                    diagnostics += (
                        "PARTIAL_ARTIFACTS_WITHHELD: non-completed job artifacts were "
                        "not published as results",
                    )
                    artifacts = ()
                diagnostics = diagnostics[:MAX_DIAGNOSTICS]

            finished_at = self.clock.now_iso()
            result = ResultEnvelope(
                job_id=job_id,
                state=state,
                validation_level=validation_level,
                artifacts=tuple(artifacts[:MAX_ARTIFACTS]),
                diagnostics=diagnostics[:MAX_DIAGNOSTICS],
                backend=envelope.backend,
                builder_revision=envelope.builder_revision,
                spec_sha256=envelope.spec_sha256,
                created_at=envelope.created_at,
                finished_at=finished_at,
                duration_seconds=round(elapsed, 6),
                mock_only=state == "mock_only",
                native_builder_invoked=native_invoked,
                error_code=redact_text(error_code, limit=80) if error_code else None,
            )

            try:
                self.layout.write_json(
                    f"results/{job_id}/result.json", result.to_dict(), replace=False
                )
            except FileExistsError:
                # An earlier attempt won the race; its immutable result is authoritative.
                existing = self.result(job_id)
                if existing is not None:
                    result = existing
            except (BridgeError, OSError) as exc:
                self._log(
                    job_id,
                    "result_write_failed",
                    error=exception_summary(exc),
                )
                raise BridgeError(
                    f"could not publish result for {job_id}: {exc}",
                    diagnostics=(
                        f"RESULT_WRITE_FAILED: {exception_summary(exc)}",
                    ),
                ) from exc

            self._write_status(job_id, result.state, attempts, result.diagnostics)
            self._log(
                job_id,
                "job_finished",
                state=result.state,
                validation_level=result.validation_level,
                duration_seconds=result.duration_seconds,
                artifact_count=len(result.artifacts),
                error_code=result.error_code,
            )
            return result
        finally:
            renewer.stop()
            self._release_lease(job_id, lease_token)

    # ------------------------------------------------------------- read APIs
    def load_queued(self, job_id: str) -> tuple[JobEnvelope, SpecValidation]:
        job_id = validate_job_id(job_id)
        try:
            raw = self.layout.read_json(f"requests/{job_id}/job.json")
            envelope = JobEnvelope.from_dict(raw)
            if envelope.job_id != job_id:
                raise JobValidationError(
                    "job manifest ID does not match its directory",
                    diagnostics=(
                        "JOB_ID_MISMATCH: job.json job_id does not match requests/<id>",
                    ),
                )
            envelope.require_approved()
            expected_spec = f"requests/{job_id}/spec.json"
            if envelope.spec_relative_path != expected_spec:
                raise JobValidationError(
                    "job manifest spec path is not the canonical path",
                    diagnostics=(
                        "SPEC_PATH_MISMATCH: spec_relative_path must be "
                        f"'{expected_spec}'",
                    ),
                )
            spec = self.layout.read_json(expected_spec)
        except FileNotFoundError as exc:
            raise JobValidationError(
                "job manifest or spec is missing",
                diagnostics=("JOB_INCOMPLETE: job.json and spec.json are required",),
            ) from exc

        if not isinstance(spec, dict):
            raise JobValidationError(
                "persisted spec is not a JSON object",
                diagnostics=("SPEC_INVALID: persisted spec must be a JSON object",),
            )
        try:
            digest = sha256_hex(canonical_json_bytes(spec))
        except (TypeError, ValueError) as exc:
            raise JobValidationError(
                "persisted spec is not canonical JSON",
                diagnostics=(f"SPEC_INVALID: {exception_summary(exc)}",),
            ) from exc
        if digest != envelope.spec_sha256:
            raise JobValidationError(
                "persisted spec hash does not match the manifest",
                diagnostics=(
                    "SPEC_HASH_MISMATCH: the queued spec was modified after approval",
                ),
            )

        validation = validate_spec(spec, schema_path=self.schema_path)
        if not validation.ok:
            raise JobValidationError(
                "persisted spec no longer validates",
                diagnostics=validation.diagnostics,
            )
        if validation.target != envelope.requested_target:
            raise JobValidationError(
                "persisted spec target does not match the manifest",
                diagnostics=(
                    "TARGET_MISMATCH: manifest requested_target differs from spec target",
                ),
            )
        return envelope, validation

    def result(self, job_id: str) -> ResultEnvelope | None:
        job_id = validate_job_id(job_id)
        path = self.layout.result_path(job_id)
        if not path.exists():
            return None
        try:
            raw = self.layout.read_json(f"results/{job_id}/result.json")
            result = ResultEnvelope.from_dict(raw)
        except FileNotFoundError:
            return None
        if result.job_id != job_id:
            raise JobValidationError(
                "result manifest ID does not match its directory",
                diagnostics=("JOB_ID_MISMATCH: result.json job_id is wrong",),
            )
        return result

    def status(self, job_id: str) -> JobStatus:
        job_id = validate_job_id(job_id)
        result = self.result(job_id)
        if result is not None:
            return JobStatus(
                job_id=job_id,
                state=result.state,
                updated_at=result.finished_at,
                attempts=self._attempts(job_id),
                diagnostics=result.diagnostics,
            )
        status_path = self.layout.status_path(job_id)
        if status_path.exists():
            try:
                raw = self.layout.read_json(f"requests/{job_id}/status.json")
                status = JobStatus.from_dict(raw)
            except BridgeError as exc:
                raise JobValidationError(
                    "status manifest is unreadable",
                    diagnostics=(f"STATUS_INVALID: {exception_summary(exc)}",),
                ) from exc
            if status.job_id != job_id:
                raise JobValidationError(
                    "status manifest ID does not match its directory",
                    diagnostics=("JOB_ID_MISMATCH: status.json job_id is wrong",),
                )
            return status
        if self.layout.job_path(job_id).exists():
            return JobStatus(
                job_id=job_id,
                state="queued",
                updated_at=self.clock.now_iso(),
                attempts=0,
                diagnostics=(),
            )
        raise JobNotFoundError(f"job {job_id} was not found")

    # --------------------------------------------------------------- recovery
    def recover(self) -> tuple[ResultEnvelope, ...]:
        """Reconcile jobs left queued or interrupted by a crash.

        A live lease is left alone.  A stale lease plus partial staging work is
        quarantined and recorded as failed; an orphaned queued job is recorded as
        interrupted rather than silently re-run.
        """

        results: list[ResultEnvelope] = []
        requests_root = self.layout.path_for("requests")
        if requests_root.exists():
            try:
                entries = list(os.scandir(requests_root))
            except OSError:
                entries = []
            for entry in entries:
                if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
                    continue
                try:
                    job_id = validate_job_id(entry.name)
                except UnsafePathError:
                    continue

                try:
                    existing = self.result(job_id)
                except BridgeError as exc:
                    # Corrupt result: move it aside, then publish a recovery failure.
                    self._quarantine_dirs(job_id, ("results",), "corrupt_result")
                    envelope = None
                    validation = None
                    result = self._write_recovery_result(
                        job_id,
                        envelope,
                        "CORRUPT_RESULT_QUARANTINED",
                        (f"CORRUPT_RESULT: {exception_summary(exc)}",),
                    )
                    results.append(result)
                    continue
                if existing is not None:
                    self._sync_status(existing)
                    results.append(existing)
                    continue

                if self._lease_active(job_id):
                    continue
                self._remove_stale_lease(job_id)

                try:
                    envelope, validation = self.load_queued(job_id)
                except (BridgeError, OSError) as exc:
                    diagnostics = (
                        f"INVALID_JOB_MANIFEST: {exception_summary(exc)}",
                    )
                    if isinstance(exc, JobValidationError):
                        diagnostics = exc.diagnostics
                    result = self._write_recovery_result(
                        job_id, None, "INVALID_JOB_MANIFEST", diagnostics
                    )
                    results.append(result)
                    continue

                partial = self._has_partial_work(job_id)
                if partial:
                    quarantined, problems = self._quarantine_dirs(
                        job_id, ("staging", "generated"), "recovered_incomplete"
                    )
                    diagnostics = (
                        "RECOVERED_INCOMPLETE_BUILD: a crash left partial build work; "
                        "it was quarantined and is not published.",
                        *(f"ARTIFACTS_QUARANTINED: {item}" for item in quarantined),
                        *problems,
                    )
                    result = self._write_recovery_result(
                        job_id,
                        envelope,
                        "RECOVERED_INCOMPLETE_BUILD",
                        diagnostics,
                    )
                else:
                    result = self._write_recovery_result(
                        job_id,
                        envelope,
                        "INTERRUPTED_BEFORE_BUILD",
                        (
                            "INTERRUPTED_BEFORE_BUILD: the job was queued but no builder "
                            "completed it; it was not silently re-run.",
                        ),
                    )
                results.append(result)

        self._cleanup_stale_indexes()
        return tuple(results)

    # ---------------------------------------------------------------- helpers
    def _replay(self, job_id: str, idempotency_key: str) -> EnqueuedJob:
        envelope, validation = self.load_queued(job_id)
        if envelope.idempotency_key != idempotency_key:
            raise JobConflictError(
                "job ID is already bound to a different idempotency key",
                diagnostics=(
                    "JOB_CONFLICT: the same job ID was submitted with different "
                    "content; nothing was overwritten",
                ),
                job_id=job_id,
            )
        return EnqueuedJob(
            job_id=job_id,
            envelope=envelope,
            validation=validation,
            replayed=True,
            existing_result=self.result(job_id),
        )

    def _lookup_index(self, idempotency_key: str) -> str | None:
        path = self.layout.index_path(idempotency_key)
        if not path.exists():
            return None
        try:
            raw = self.layout.read_json(
                f"index/{idempotency_key}.json", max_bytes=16 * 1024
            )
        except BridgeError as exc:
            raise JobValidationError(
                "idempotency index is unreadable",
                diagnostics=(f"INDEX_INVALID: {exception_summary(exc)}",),
            ) from exc
        if not isinstance(raw, dict) or raw.get("idempotency_key") != idempotency_key:
            raise JobValidationError(
                "idempotency index is malformed",
                diagnostics=("INDEX_INVALID: idempotency_key does not match its file",),
            )
        job_id = raw.get("job_id")
        try:
            job_id = validate_job_id(job_id)
        except UnsafePathError as exc:
            raise JobValidationError(
                "idempotency index holds an invalid job ID",
                diagnostics=(f"INDEX_INVALID: {exc}",),
            ) from exc
        if self.layout.job_path(job_id).exists():
            return job_id
        # Crash between reserving the index and writing the manifest: stale.
        try:
            path.unlink()
        except OSError as exc:
            raise JobValidationError(
                "stale idempotency index could not be removed",
                diagnostics=(f"INDEX_INVALID: {exception_summary(exc)}",),
            ) from exc
        return None

    def _reserve_index(self, idempotency_key: str, job_id: str) -> str | None:
        payload = {
            "idempotency_key": idempotency_key,
            "job_id": job_id,
            "created_at": self.clock.now_iso(),
        }
        for _ in range(3):
            try:
                self.layout.write_json(
                    f"index/{idempotency_key}.json", payload, replace=False
                )
                return None
            except FileExistsError:
                existing = self._lookup_index(idempotency_key)
                if existing is not None:
                    return existing
        raise JobConflictError(
            "could not reserve an idempotency index",
            diagnostics=("IDEMPOTENCY_RACE: the index could not be reserved",),
            job_id=job_id,
        )

    def _remove_own_index(self, idempotency_key: str, job_id: str) -> None:
        path = self.layout.index_path(idempotency_key)
        try:
            raw = self.layout.read_json(
                f"index/{idempotency_key}.json", max_bytes=16 * 1024
            )
            if isinstance(raw, dict) and raw.get("job_id") == job_id:
                path.unlink()
        except (BridgeError, OSError):
            return

    def _sanitize_adapter_result(
        self,
        job_id: str,
        validation: SpecValidation,
        result: AdapterResult,
    ) -> tuple[AdapterResult | None, tuple[str, ...]]:
        problems: list[str] = []
        if not isinstance(result, AdapterResult):
            return None, (
                "ADAPTER_RESULT_REJECTED: adapter did not return an AdapterResult",
            )
        if result.state not in FINAL_STATES:
            problems.append(
                f"ADAPTER_STATE_INVALID: '{result.state}' is not a final state"
            )
        if result.validation_level not in {
            "NONE",
            "SPEC_VALID",
            "BUILT",
            "LABVIEW_LOADABLE",
            "RUNNABLE",
            "FUNCTIONALLY_TESTED",
            "HARDWARE_VALIDATED",
        }:
            problems.append("ADAPTER_VALIDATION_INVALID: unknown validation level")
        if result.validation_level == "HARDWARE_VALIDATED":
            problems.append(
                "HARDWARE_VALIDATION_UNSUPPORTED: this bridge has no supervised "
                "hardware process and cannot accept HARDWARE_VALIDATED"
            )
        if not isinstance(result.diagnostics, (tuple, list)):
            problems.append("ADAPTER_DIAGNOSTICS_INVALID: diagnostics must be a sequence")
        if not isinstance(result.artifacts, (tuple, list)):
            problems.append("ADAPTER_ARTIFACTS_INVALID: artifacts must be a sequence")

        artifacts: list[str] = []
        raw_artifacts = result.artifacts if isinstance(result.artifacts, (tuple, list)) else ()
        if len(raw_artifacts) > MAX_ARTIFACTS:
            problems.append("ADAPTER_ARTIFACTS_INVALID: too many artifacts")
        for artifact in raw_artifacts[:MAX_ARTIFACTS]:
            if not isinstance(artifact, str):
                problems.append("ADAPTER_ARTIFACTS_INVALID: artifact path is not a string")
                continue
            try:
                normalized = normalize_relative(artifact)
            except UnsafePathError as exc:
                problems.append(f"UNSAFE_ARTIFACT_PATH: {exc}")
                continue
            allowed_prefixes = (
                f"results/{job_id}/",
                f"logs/{job_id}/",
                f"generated/{job_id}/",
            )
            if not normalized.startswith(allowed_prefixes):
                problems.append(
                    f"ARTIFACT_OUTSIDE_JOB: '{normalized}' is not inside this job's "
                    "result/log/generated directory"
                )
                continue
            try:
                path = self.layout.path_for(normalized)
            except UnsafePathError as exc:
                problems.append(f"UNSAFE_ARTIFACT_PATH: {exc}")
                continue
            if not path.is_file():
                problems.append(
                    f"ADAPTER_ARTIFACT_MISSING: '{normalized}' does not exist as a file"
                )
                continue
            if not self.adapter.produces_native_artifacts:
                if normalized.lower().endswith(".vi"):
                    problems.append(
                        "FABRICATED_VI_ARTIFACT: the mock adapter may never produce a "
                        ".vi artifact"
                    )
                    continue
                if not normalized.startswith(f"results/{job_id}/"):
                    problems.append(
                        "MOCK_ARTIFACT_OUTSIDE_RESULTS: mock artifacts must stay in "
                        "results/<job_id>/"
                    )
                    continue
            else:
                if normalized.lower().endswith(".vi"):
                    if not normalized.startswith(f"generated/{job_id}/"):
                        problems.append(
                            "NATIVE_ARTIFACT_OUTSIDE_GENERATED: generated .vi files "
                            "must live in generated/<job_id>/"
                        )
                        continue
                    try:
                        if path.stat().st_size <= 0:
                            problems.append(
                                f"EMPTY_VI_ARTIFACT: '{normalized}' is empty"
                            )
                            continue
                    except OSError:
                        problems.append(
                            f"ADAPTER_ARTIFACT_UNREADABLE: '{normalized}'"
                        )
                        continue
            artifacts.append(normalized)

        if self.adapter.produces_native_artifacts:
            if result.state == "completed":
                if not any(item.lower().endswith(".vi") for item in artifacts):
                    problems.append(
                        "MISSING_VI_ARTIFACT: completed native result has no .vi"
                    )
                if result.validation_level in ("NONE", "SPEC_VALID"):
                    problems.append(
                        "MISSING_VALIDATION_EVIDENCE: completed requires at least BUILT"
                    )
        else:
            if result.state == "completed":
                problems.append(
                    "FALSE_NATIVE_CLAIM: the mock adapter can never report completed"
                )
            if result.state == "mock_only" and result.validation_level != "NONE":
                problems.append(
                    "FALSE_VALIDATION_CLAIM: mock_only must report validation NONE"
                )
            if result.validation_level != "NONE":
                problems.append(
                    "FALSE_VALIDATION_CLAIM: the mock adapter has no native evidence"
                )

        native_invoked = (
            result.metadata.get("native_builder_invoked", False)
            if isinstance(result.metadata, Mapping)
            else None
        )
        if not isinstance(native_invoked, bool):
            problems.append("ADAPTER_METADATA_INVALID: native_builder_invoked must be bool")
            native_invoked = False
        if not self.adapter.produces_native_artifacts and native_invoked:
            problems.append(
                "FALSE_NATIVE_CLAIM: the mock adapter claims a native builder was invoked"
            )
        if (
            self.adapter.produces_native_artifacts
            and result.state == "completed"
            and native_invoked is not True
        ):
            problems.append(
                "MISSING_NATIVE_EVIDENCE: completed native result did not report "
                "native_builder_invoked=True"
            )

        if problems:
            return None, tuple(f"ADAPTER_RESULT_REJECTED: {item}" for item in problems)

        return (
            AdapterResult(
                state=result.state,
                validation_level=result.validation_level,
                artifacts=tuple(artifacts),
                diagnostics=clean_diagnostics(result.diagnostics),
                error_code=result.error_code,
                metadata={"native_builder_invoked": native_invoked},
            ),
            (),
        )

    def _write_recovery_result(
        self,
        job_id: str,
        envelope: JobEnvelope | None,
        code: str,
        diagnostics: tuple[str, ...],
    ) -> ResultEnvelope:
        now = self.clock.now_iso()
        result = ResultEnvelope(
            job_id=job_id,
            state="failed",
            validation_level="NONE",
            artifacts=(),
            diagnostics=clean_diagnostics(diagnostics)[:MAX_DIAGNOSTICS],
            backend=envelope.backend if envelope is not None else "unknown",
            builder_revision=(
                envelope.builder_revision if envelope is not None else BUILDER_REVISION
            ),
            spec_sha256=envelope.spec_sha256 if envelope is not None else None,
            created_at=envelope.created_at if envelope is not None else now,
            finished_at=now,
            duration_seconds=0.0,
            mock_only=False,
            native_builder_invoked=False,
            error_code=code,
        )
        try:
            self.layout.write_json(
                f"results/{job_id}/result.json", result.to_dict(), replace=False
            )
        except FileExistsError:
            existing = self.result(job_id)
            if existing is not None:
                return existing
        except (BridgeError, OSError) as exc:
            self._log(job_id, "recovery_result_failed", error=exception_summary(exc))
            raise BridgeError(
                "could not publish recovery result",
                diagnostics=(f"RECOVERY_RESULT_FAILED: {exception_summary(exc)}",),
            ) from exc
        self._write_status(job_id, "failed", self._attempts(job_id), result.diagnostics)
        self._log(job_id, "job_recovered", error_code=code)
        return result

    def _has_partial_work(self, job_id: str) -> bool:
        for name in ("staging", "generated"):
            try:
                directory = self.layout.path_for(f"{name}/{job_id}")
            except UnsafePathError:
                return True
            if not directory.exists():
                continue
            try:
                with os.scandir(directory) as iterator:
                    if any(True for _ in iterator):
                        return True
            except OSError:
                return True
        return False

    def _quarantine_dirs(
        self, job_id: str, names: tuple[str, ...], reason: str
    ) -> tuple[tuple[str, ...], tuple[str, ...]]:
        moved: list[str] = []
        problems: list[str] = []
        stamp = self.clock.now_iso()
        try:
            destination_root = self.layout.quarantine_root(job_id, f"{stamp}-{reason}")
            if destination_root.exists():
                destination_root = self.layout.quarantine_root(
                    job_id, f"{stamp}-{reason}-{uuid.uuid4().hex[:8]}"
                )
        except UnsafePathError as exc:
            return (), (f"QUARANTINE_FAILED: {exc}",)
        for name in names:
            try:
                source = self.layout.path_for(f"{name}/{job_id}")
            except UnsafePathError as exc:
                problems.append(f"QUARANTINE_FAILED: {name}: {exc}")
                continue
            if not source.exists():
                continue
            destination = destination_root / name
            try:
                self.layout.ensure_dir(
                    f"quarantine/{job_id}/{destination_root.name}"
                )
                try:
                    os.replace(source, destination)
                except OSError:
                    shutil.move(str(source), str(destination))
                moved.append(
                    f"quarantine/{job_id}/{destination_root.name}/{name}"
                )
            except (OSError, BridgeError) as exc:
                problems.append(
                    f"QUARANTINE_FAILED: {name}: {exception_summary(exc)}"
                )
        return tuple(moved), tuple(problems)

    # ------------------------------------------------------------------ lease
    def _lease_duration(self, timeout_seconds: float) -> float:
        """Return a lease that cannot expire before the job deadline.

        A job may legitimately run for its full ``timeout_seconds``.  The lease
        therefore lasts for at least the timeout plus a grace period, even when
        the configured baseline TTL is shorter.
        """
        return max(
            self.lease_ttl_seconds,
            float(timeout_seconds) + LEASE_GRACE_SECONDS,
        )

    def _lease_renew_interval(self, lease_seconds: float) -> float:
        if self.lease_renew_interval_seconds is not None:
            configured = self.lease_renew_interval_seconds
        else:
            configured = max(
                MIN_LEASE_RENEW_INTERVAL_SECONDS,
                min(
                    MAX_LEASE_RENEW_INTERVAL_SECONDS,
                    lease_seconds / 3.0,
                ),
            )
        # Always renew well before expiry, even if a caller supplied a large
        # interval explicitly.
        return max(0.001, min(configured, lease_seconds / 2.0))

    def _acquire_lease(self, job_id: str, lease_seconds: float) -> str | None:
        token = uuid.uuid4().hex
        lease = {
            "job_id": job_id,
            "token": token,
            "pid": os.getpid(),
            "created_at": self.clock.now_iso(),
            "expires_at": self.clock.wall_time() + lease_seconds,
            "lease_seconds": lease_seconds,
        }
        relative = f"requests/{job_id}/.lease"
        for attempt in range(2):
            try:
                self.layout.write_json(relative, lease, replace=False)
                self._log(job_id, "lease_acquired", token=token)
                return token
            except FileExistsError:
                if self._lease_active(job_id):
                    return None
                self._remove_stale_lease(job_id)
                if attempt == 1:
                    return None
            except (BridgeError, OSError) as exc:
                raise BridgeError(
                    "could not acquire the job lease",
                    diagnostics=(f"LEASE_FAILED: {exception_summary(exc)}",),
                ) from exc
        return None

    def _renew_lease(self, job_id: str, token: str, lease_seconds: float) -> bool:
        """Extend our own lease; never overwrite a lease held by someone else."""
        relative = f"requests/{job_id}/.lease"
        try:
            raw = self.layout.read_json(relative, max_bytes=8 * 1024)
        except (BridgeError, OSError):
            return False
        if not isinstance(raw, dict) or raw.get("token") != token:
            return False
        renewed = dict(raw)
        renewed["renewed_at"] = self.clock.now_iso()
        renewed["expires_at"] = self.clock.wall_time() + lease_seconds
        renewed["lease_seconds"] = lease_seconds
        try:
            self.layout.write_json(relative, renewed, replace=True)
        except (BridgeError, OSError):
            return False
        return True

    def _lease_active(self, job_id: str) -> bool:
        try:
            raw = self.layout.read_json(f"requests/{job_id}/.lease", max_bytes=8 * 1024)
        except (BridgeError, FileNotFoundError):
            return False
        if not isinstance(raw, dict):
            return False
        expires = raw.get("expires_at")
        if isinstance(expires, bool) or not isinstance(expires, (int, float)):
            return False
        return float(expires) > self.clock.wall_time()

    def _remove_stale_lease(self, job_id: str) -> None:
        try:
            path = self.layout.path_for(f"requests/{job_id}/.lease")
            if path.exists():
                path.unlink()
        except (OSError, UnsafePathError):
            return

    def _release_lease(self, job_id: str, token: str) -> None:
        try:
            path = self.layout.path_for(f"requests/{job_id}/.lease")
            if not path.exists():
                return
            raw = self.layout.read_json(f"requests/{job_id}/.lease", max_bytes=8 * 1024)
            if isinstance(raw, dict) and raw.get("token") == token:
                path.unlink()
        except (BridgeError, OSError, UnsafePathError):
            return

    # ----------------------------------------------------------------- status
    def _attempts(self, job_id: str) -> int:
        try:
            raw = self.layout.read_json(
                f"requests/{job_id}/status.json", max_bytes=16 * 1024
            )
            value = raw.get("attempts") if isinstance(raw, dict) else None
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                return value
        except (BridgeError, OSError):
            return 0
        return 0

    def _write_status(
        self,
        job_id: str,
        state: str,
        attempts: int,
        diagnostics: tuple[str, ...],
    ) -> None:
        try:
            self.layout.write_json(
                f"requests/{job_id}/status.json",
                JobStatus(
                    job_id=job_id,
                    state=state,
                    updated_at=self.clock.now_iso(),
                    attempts=attempts,
                    diagnostics=clean_diagnostics(diagnostics)[:MAX_DIAGNOSTICS],
                ).to_dict(),
                replace=True,
            )
        except (BridgeError, OSError) as exc:
            self._log(job_id, "status_write_failed", error=exception_summary(exc))

    def _sync_status(self, result: ResultEnvelope) -> None:
        self._write_status(
            result.job_id,
            result.state,
            self._attempts(result.job_id),
            result.diagnostics,
        )

    # -------------------------------------------------------------------- log
    def _log(self, job_id: str, event: str, **fields: Any) -> None:
        try:
            self.layout.ensure_dir(f"logs/{job_id}")
            DiagnosticLog(self.layout.log_path(job_id)).event(event, **fields)
        except (BridgeError, OSError):
            return

    def _cleanup_stale_indexes(self) -> None:
        try:
            index_root = self.layout.path_for("index")
        except UnsafePathError:
            return
        if not index_root.exists():
            return
        try:
            entries = list(os.scandir(index_root))
        except OSError:
            return
        for entry in entries:
            if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                continue
            name = entry.name
            if not name.endswith(".json") or len(name) != 69:
                continue
            key = name[:-5]
            try:
                path = self.layout.index_path(key)
                raw = self.layout.read_json(f"index/{key}.json", max_bytes=16 * 1024)
                job_id = raw.get("job_id") if isinstance(raw, dict) else None
                job_id = validate_job_id(job_id)
            except (BridgeError, OSError, UnsafePathError):
                continue
            try:
                if not self.layout.job_path(job_id).exists():
                    path.unlink()
            except (BridgeError, OSError, UnsafePathError):
                continue


class _LeaseRenewer:
    """Extend a live lease while the adapter is executing.

    The lease already lasts longer than the job deadline, but renewal protects
    jobs whose adapter ignores its timeout or whose execution is unexpectedly
    slow.  Renewal never resurrects a lease that was removed or stolen: the
    token must still match the file on disk.
    """

    def __init__(
        self,
        queue: "JobQueue",
        job_id: str,
        token: str,
        lease_seconds: float,
        *,
        interval_seconds: float,
    ) -> None:
        self._queue = queue
        self._job_id = job_id
        self._token = token
        self._lease_seconds = lease_seconds
        self._interval = interval_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._loop,
            name=f"labview-ai-lease-{job_id[:8]}",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=max(1.0, self._interval * 2.0))

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            self._queue._renew_lease(self._job_id, self._token, self._lease_seconds)


def _validated_timeout(timeout_seconds: float, *, job_id: str | None) -> float:
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise BuildRejectedError(
            "timeout must be a number",
            diagnostics=("INVALID_TIMEOUT: timeout_seconds must be a number",),
            job_id=_safe_job_id(job_id, allow_none=True),
        )
    value = float(timeout_seconds)
    if not 0 < value <= 600:
        raise BuildRejectedError(
            "timeout is outside the allowed range",
            diagnostics=("INVALID_TIMEOUT: timeout_seconds must be > 0 and <= 600",),
            job_id=_safe_job_id(job_id, allow_none=True),
        )
    return value


def _safe_job_id(value: str | None, *, allow_none: bool = False) -> str:
    if value:
        try:
            return validate_job_id(value)
        except UnsafePathError:
            pass
    return new_job_id()


def _idempotency_key(
    *, validation: SpecValidation, target: str, backend: str
) -> str:
    return sha256_json(
        {
            "action": ACTION_GENERATE_VI,
            "backend": backend,
            "builder_revision": BUILDER_REVISION,
            "registry_revision": REGISTRY_REVISION,
            "requested_target": target,
            "spec": validation.spec,
        }
    )
