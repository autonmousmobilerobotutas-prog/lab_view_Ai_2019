"""Adapter interface between the durable queue and a builder backend.

Only two backends exist today: a truthful mock and a deliberately blocked
native dispatcher.  A future Windows adapter must satisfy the same interface
after the M0 proof; nothing in this module can create a VI.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Mapping, Protocol

from .diagnostics import DiagnosticLog
from .paths import WorkspaceLayout

if TYPE_CHECKING:  # pragma: no cover - typing only
    from .manifests import JobEnvelope


@dataclass(frozen=True, slots=True)
class JobContext:
    layout: WorkspaceLayout
    job_id: str
    envelope: "JobEnvelope"
    spec: Mapping[str, Any]
    spec_sha256: str
    log: DiagnosticLog


@dataclass(frozen=True, slots=True)
class AdapterResult:
    """Outcome reported by an adapter, before queue-level sanitisation."""

    state: str
    validation_level: str = "NONE"
    artifacts: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()
    error_code: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)


class BuilderAdapter(Protocol):
    name: str
    produces_native_artifacts: bool

    def available(self) -> tuple[bool, tuple[str, ...]]: ...

    def build(self, context: JobContext, *, timeout_seconds: float) -> AdapterResult: ...
