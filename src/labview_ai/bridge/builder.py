"""BuilderPort implementation for the approved-job bridge.

The default on Omarchy/Linux is an explicit MOCK_ONLY backend.  Requesting the
native backend never falls back to mock: it returns a blocked result with the
missing native prerequisites.  This keeps the UI honest and prevents a
simulated report from being presented as a real VI build.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from ..contracts import BuildResult
from .adapter import BuilderAdapter
from .diagnostics import clean_diagnostics
from .errors import (
    BridgeError,
    BuildRejectedError,
    JobInProgressError,
    JobValidationError,
    SpecValidationError,
    UnsafePathError,
)
from .ids import new_job_id
from .manifests import BUILDER_REVISION, DEFAULT_TIMEOUT_SECONDS, JobStatus, ResultEnvelope
from .mock_adapter import MockBuilderAdapter, MockOptions
from .native_adapter import NativeDispatcherAdapter, NativeReadiness
from .paths import WorkspaceLayout
from .queue import JobQueue
from .util import Clock, exception_summary, system_clock

_MOCK_NATIVE_NOTE = (
    "MOCK_ONLY: the native LabVIEW 2019 builder is unavailable on this host; "
    "no LabVIEW process was started and no .vi file was created."
)


class BridgeBuilder:
    """Implements ``labview_ai.contracts.BuilderPort`` with fail-closed rules."""

    def __init__(
        self,
        workspace: str | Path,
        *,
        backend: str = "auto",
        mock_options: MockOptions | None = None,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        evidence_path: str | Path | None = None,
        dispatcher_path: str | Path | None = None,
        platform_name: str | None = None,
        clock: Clock | None = None,
        schema_path: Path | None = None,
        lease_ttl_seconds: float = 300.0,
    ) -> None:
        if backend not in ("auto", "mock", "native"):
            raise ValueError("backend must be 'auto', 'mock' or 'native'")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.workspace = WorkspaceLayout(workspace)
        self.clock = clock or system_clock
        self.timeout_seconds = float(timeout_seconds)
        self._native = NativeDispatcherAdapter(
            evidence_path=evidence_path,
            dispatcher_path=dispatcher_path,
            platform_name=platform_name,
        )
        native_ready, native_diagnostics = self._native.available()

        notes = tuple((mock_options.notes if mock_options else ()))
        if backend == "auto":
            if native_ready:
                self._backend = "native"
            else:
                self._backend = "mock"
                reason = native_diagnostics[0] if native_diagnostics else "unknown reason"
                notes = (*notes, f"{_MOCK_NATIVE_NOTE} Reason: {reason}")
        elif backend == "mock":
            self._backend = "mock"
            notes = (
                *notes,
                "MOCK_ONLY: the mock backend was explicitly requested; no native "
                "build was attempted.",
            )
        else:
            self._backend = "native"

        base = mock_options or MockOptions()
        self._mock = MockBuilderAdapter(
            MockOptions(
                delay_seconds=base.delay_seconds,
                simulate=base.simulate,
                notes=notes,
            )
        )
        adapter: BuilderAdapter = self._native if self._backend == "native" else self._mock
        self.queue = JobQueue(
            self.workspace,
            adapter,
            clock=self.clock,
            lease_ttl_seconds=lease_ttl_seconds,
            schema_path=schema_path,
        )

    # ------------------------------------------------------------- properties
    @property
    def backend(self) -> str:
        return self._backend

    @property
    def mock_only(self) -> bool:
        return self._backend == "mock"

    def native_readiness(self) -> NativeReadiness:
        return self._native.readiness()

    # ------------------------------------------------------------ BuilderPort
    def build(self, spec: Mapping[str, Any], *, approved: bool = False) -> BuildResult:
        if approved is not True:
            return BuildResult(
                job_id=new_job_id(),
                state="blocked",
                validation_level="NONE",
                artifacts=(),
                diagnostics=(
                    "APPROVAL_REQUIRED: BuilderPort.build refuses to queue or build "
                    "without explicit approved=True; nothing was written",
                ),
            )
        if not isinstance(spec, Mapping):
            return BuildResult(
                job_id=new_job_id(),
                state="blocked",
                validation_level="NONE",
                artifacts=(),
                diagnostics=("SPEC_INVALID: the VI spec must be a mapping/object",),
            )
        try:
            result = self.queue.submit(
                spec,
                approved=True,
                backend=self._backend,
                timeout_seconds=self.timeout_seconds,
            )
        except JobInProgressError as exc:
            return BuildResult(
                job_id=exc.job_id,
                state="building",
                validation_level="NONE",
                artifacts=(),
                diagnostics=clean_diagnostics(exc.diagnostics),
            )
        except (
            SpecValidationError,
            JobValidationError,
            BuildRejectedError,
            UnsafePathError,
        ) as exc:
            return BuildResult(
                job_id=_display_job_id(getattr(exc, "job_id", None)),
                state="blocked",
                validation_level="NONE",
                artifacts=(),
                diagnostics=clean_diagnostics(exc.diagnostics),
            )
        except BridgeError as exc:
            return BuildResult(
                job_id=_display_job_id(getattr(exc, "job_id", None)),
                state="failed",
                validation_level="NONE",
                artifacts=(),
                diagnostics=clean_diagnostics(exc.diagnostics),
            )
        except Exception as exc:  # keep the UI alive; never claim success
            return BuildResult(
                job_id=new_job_id(),
                state="failed",
                validation_level="NONE",
                artifacts=(),
                diagnostics=(
                    "BUILD_INTERNAL_ERROR: the bridge raised an unexpected exception; "
                    "no success is claimed.",
                    f"BUILD_INTERNAL_ERROR_TYPE: {exception_summary(exc)}",
                ),
            )
        return _to_build_result(result)

    # -------------------------------------------------------------- reporting
    def recover(self) -> tuple[ResultEnvelope, ...]:
        return self.queue.recover()

    def status(self, job_id: str) -> JobStatus:
        return self.queue.status(job_id)

    def result(self, job_id: str) -> ResultEnvelope | None:
        return self.queue.result(job_id)

    def describe(self) -> dict[str, Any]:
        readiness = self._native.readiness()
        return {
            "backend": self._backend,
            "mock_only": self.mock_only,
            "native_available": readiness.available,
            "native_diagnostics": list(readiness.diagnostics),
            "builder_revision": BUILDER_REVISION,
            "native_verified": False,
        }


def _to_build_result(result: ResultEnvelope) -> BuildResult:
    return BuildResult(
        job_id=result.job_id,
        state=result.state,  # type: ignore[arg-type]
        validation_level=result.validation_level,  # type: ignore[arg-type]
        artifacts=result.artifacts,
        diagnostics=result.diagnostics,
    )


def _display_job_id(value: Any) -> str:
    if isinstance(value, str):
        from .ids import validate_job_id

        try:
            return validate_job_id(value)
        except UnsafePathError:
            pass
    return new_job_id()
