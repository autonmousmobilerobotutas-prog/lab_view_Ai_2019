"""Fake PlannerPort / BuilderPort / health probe implementations for UI tests.

These are local test doubles only: they never touch NI software, Windows APIs,
the network or the filesystem.
"""
from __future__ import annotations

import copy
import json
import threading
from pathlib import Path
from typing import Any

from labview_ai.contracts import BuildResult, GenerationRequest, PlanResult
from labview_ai.ui.health import OllamaStatus

ROOT = Path(__file__).resolve().parents[2]


def example_spec(target: str = "host") -> dict[str, Any]:
    """Load the checked-in canonical example and point it at *target*."""
    spec = json.loads((ROOT / "examples" / "add-two-numbers.v1.json").read_text("utf-8"))
    spec = copy.deepcopy(spec)
    spec["vi"]["target"] = target
    return spec


def valid_plan(target: str = "host") -> PlanResult:
    return PlanResult(
        status="valid",
        spec=example_spec(target),
        diagnostics=("fake planner: schema + semantic validation passed",),
        provenance=("tests/ui/fakes.py",),
    )


def draft_plan(target: str = "host") -> PlanResult:
    return PlanResult(
        status="draft",
        spec=example_spec(target),
        diagnostics=("fake planner: candidate not validated",),
        provenance=("tests/ui/fakes.py",),
    )


def blocked_plan() -> PlanResult:
    return PlanResult(
        status="blocked",
        diagnostics=("fake planner: rejected — node key not in registry",),
        provenance=("tests/ui/fakes.py",),
    )


def mock_only_result() -> BuildResult:
    return BuildResult(
        job_id="fake-job-0001",
        state="mock_only",
        validation_level="NONE",
        artifacts=(),
        diagnostics=("fake builder: simulated job report; no .vi created",),
    )


class FakePlanner:
    """Scripted PlannerPort. Records every request it receives."""

    def __init__(
        self,
        results: list[PlanResult] | None = None,
        *,
        error: Exception | None = None,
        gate: threading.Event | None = None,
        delay: float = 0.0,
    ) -> None:
        self.calls: list[GenerationRequest] = []
        self._results = list(results or [])
        self._error = error
        self._gate = gate
        self._delay = delay

    def plan(self, request: GenerationRequest) -> PlanResult:
        self.calls.append(request)
        if self._gate is not None:
            self._gate.wait(timeout=10.0)
        if self._delay:
            threading.Event().wait(self._delay)
        if self._error is not None:
            raise self._error
        if not self._results:
            raise AssertionError("FakePlanner: no scripted PlanResult left")
        return self._results.pop(0) if len(self._results) > 1 else self._results[0]


class FakeBuilder:
    """Scripted BuilderPort. Records spec + approved flag for every call."""

    def __init__(
        self,
        results: list[BuildResult] | None = None,
        *,
        error: Exception | None = None,
        gate: threading.Event | None = None,
    ) -> None:
        self.calls: list[dict[str, Any]] = []
        self._results = list(results or [])
        self._error = error
        self._gate = gate

    def build(self, spec: dict[str, Any], *, approved: bool = False) -> BuildResult:
        self.calls.append({"spec": spec, "approved": approved})
        if self._gate is not None:
            self._gate.wait(timeout=10.0)
        if not approved:
            # Real contract requirement: unapproved builds fail closed.
            return BuildResult(
                job_id="fake-rejected",
                state="blocked",
                diagnostics=("fake builder fail-closed: approved=False",),
            )
        if self._error is not None:
            raise self._error
        if not self._results:
            return mock_only_result()
        return self._results.pop(0) if len(self._results) > 1 else self._results[0]


class FakeProbe:
    """Deterministic health probe: no sockets are opened."""

    def __init__(self, status: OllamaStatus | None = None) -> None:
        self.calls = 0
        self._status = status or OllamaStatus(
            "not_running",
            "Ollama is not running at 127.0.0.1:11434 (fake). "
            "Planning falls back to the offline template demo (not AI).",
        )

    def probe(self, timeout: float = 1.5) -> OllamaStatus:
        self.calls += 1
        return self._status
