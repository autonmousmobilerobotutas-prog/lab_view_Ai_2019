"""Shared, frozen ports for the three coding agents.

The lead/integrator owns this file. Individual agents must not edit it
without a reviewed contract-change proposal.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Mapping, Protocol

Target = Literal["host", "myrio_rt"]
PlanStatus = Literal["draft", "valid", "blocked"]
BuildState = Literal[
    "mock_only", "queued", "building", "completed", "failed", "cancelled", "blocked"
]
ValidationLevel = Literal[
    "NONE",
    "SPEC_VALID",
    "BUILT",
    "LABVIEW_LOADABLE",
    "RUNNABLE",
    "FUNCTIONALLY_TESTED",
    "HARDWARE_VALIDATED",
]


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    prompt: str
    target: Target = "host"
    project_path: str | None = None


@dataclass(frozen=True, slots=True)
class PlanResult:
    status: PlanStatus
    spec: dict[str, Any] | None = None
    diagnostics: tuple[str, ...] = ()
    provenance: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BuildResult:
    job_id: str
    state: BuildState
    validation_level: ValidationLevel = "NONE"
    artifacts: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()


class PlannerPort(Protocol):
    """Agent A implements this. It must not generate native VI binaries."""

    def plan(self, request: GenerationRequest) -> PlanResult: ...


class BuilderPort(Protocol):
    """Agent B implements this. Must reject unapproved or unsafe builds."""

    def build(self, spec: Mapping[str, Any], *, approved: bool = False) -> BuildResult: ...
