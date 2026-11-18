"""Approved-job bridge for LabVIEW AI Copilot 2019.

Cross-platform Python surface status (read this before using any artifact):

* ``BridgeBuilder`` with ``backend="mock"`` or ``backend="auto"`` on Linux is
  MOCK_ONLY.  It validates and packages approved specs and writes JSON reports.
  It never creates, edits or executes a LabVIEW VI.
* ``backend="native"`` is blocked unless a Windows LabVIEW 2019 M0 proof has
  been recorded and a reviewed native runner exists.  That runner is not
  implemented in this revision.
* No motor, myRIO, FPGA or hardware operation is implemented anywhere here.

The frozen ports live in :mod:`labview_ai.contracts`; this package implements
``BuilderPort`` without changing the shared contract.
"""
from __future__ import annotations

from .adapter import AdapterResult, BuilderAdapter, JobContext
from .builder import BridgeBuilder
from .diagnostics import DiagnosticLog, clean_diagnostics, redact_text
from .errors import (
    ApprovalRequiredError,
    BridgeError,
    BuilderNotVerifiedError,
    BuilderUnavailableError,
    BuildRejectedError,
    BuildTimeoutError,
    JobConflictError,
    JobInProgressError,
    JobNotFoundError,
    JobValidationError,
    QuarantineError,
    SpecValidationError,
    UnsafePathError,
    UnsupportedTargetError,
    UntrustedNodeError,
)
from .ids import new_job_id, safe_vi_filename, validate_job_id
from .manifests import (
    ACTION_GENERATE_VI,
    BUILDER_REVISION,
    PROTOCOL_VERSION,
    JobEnvelope,
    JobStatus,
    ResultEnvelope,
    rejected_result,
)
from .mock_adapter import MockBuilderAdapter, MockOptions
from .native_adapter import (
    DISPATCHER_ENV,
    EVIDENCE_ENV,
    EVIDENCE_SCHEMA,
    NativeDispatcherAdapter,
    NativeEvidence,
    NativeReadiness,
)
from .paths import WorkspaceLayout, atomic_write_bytes, normalize_relative
from .queue import EnqueuedJob, JobQueue
from .registry import (
    NODE_REGISTRY,
    REGISTRY_REVISION,
    NodeSpec,
    PortSpec,
    get_node,
    node_keys,
)
from .spec import (
    SpecValidation,
    default_schema_path,
    registry_snapshot,
    target_support,
    validate_spec,
)

__all__ = [
    "ACTION_GENERATE_VI",
    "AdapterResult",
    "ApprovalRequiredError",
    "BridgeBuilder",
    "BridgeError",
    "BuildRejectedError",
    "BuildTimeoutError",
    "BuilderAdapter",
    "BuilderNotVerifiedError",
    "BuilderUnavailableError",
    "BUILDER_REVISION",
    "DISPATCHER_ENV",
    "DiagnosticLog",
    "EnqueuedJob",
    "EVIDENCE_ENV",
    "EVIDENCE_SCHEMA",
    "JobConflictError",
    "JobContext",
    "JobEnvelope",
    "JobInProgressError",
    "JobNotFoundError",
    "JobQueue",
    "JobStatus",
    "JobValidationError",
    "MockBuilderAdapter",
    "MockOptions",
    "NODE_REGISTRY",
    "NativeDispatcherAdapter",
    "NativeEvidence",
    "NativeReadiness",
    "NodeSpec",
    "PortSpec",
    "PROTOCOL_VERSION",
    "QuarantineError",
    "REGISTRY_REVISION",
    "ResultEnvelope",
    "SpecValidation",
    "SpecValidationError",
    "UnsafePathError",
    "UnsupportedTargetError",
    "UntrustedNodeError",
    "WorkspaceLayout",
    "atomic_write_bytes",
    "clean_diagnostics",
    "default_schema_path",
    "get_node",
    "new_job_id",
    "node_keys",
    "normalize_relative",
    "redact_text",
    "registry_snapshot",
    "rejected_result",
    "safe_vi_filename",
    "target_support",
    "validate_job_id",
    "validate_spec",
]

def create_builder() -> BridgeBuilder:
    """Wire the integrated UI to the real, explicitly MOCK_ONLY BridgeBuilder.

    Native backend activation is intentionally not automatic: a reviewed Windows
    LabVIEW 2019 M0 proof, an implemented native runner, and a separate feature
    release are required. User data stays in the OS application data directory.
    """
    from platformdirs import user_data_path

    workspace = user_data_path("LabVIEWAICopilot2019", appauthor=False) / "jobs"
    return BridgeBuilder(workspace, backend="mock")


__all__.append("create_builder")
