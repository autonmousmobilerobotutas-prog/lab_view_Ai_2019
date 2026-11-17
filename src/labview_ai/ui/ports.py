"""Dependency-injected port loading plus clearly-labelled offline demo ports.

The desktop app never imports Windows/NI code. It asks for a ``PlannerPort``
and a :class:`~labview_ai.contracts.BuilderPort` at construction time.

:func:`load_ports` prefers the real implementations from Agent A
(``labview_ai.core``) and Agent B (``labview_ai.bridge``) when those packages
expose a zero-argument ``create_planner()`` / ``create_builder()`` factory.
Until those exist it falls back to the offline demo ports below, whose
identities are surfaced in the UI so nobody mistakes them for a real model or a
real LabVIEW builder.

The demo planner is deterministic and template-based — it is explicitly **not**
AI. The demo builder returns ``mock_only`` and never creates a ``.vi`` file.
"""
from __future__ import annotations

import importlib
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from labview_ai.contracts import (
    BuilderPort,
    BuildResult,
    GenerationRequest,
    PlannerPort,
    PlanResult,
)

_ADD_TEMPLATE: dict[str, Any] = {
    "schema_version": "1.0.0",
    "vi": {
        "name": "Add_Two_Numbers",
        "target": "host",
        "description": "Sum two DBL inputs.",
    },
    "controls": [
        {"id": "a", "name": "A", "data_type": "DBL"},
        {"id": "b", "name": "B", "data_type": "DBL"},
    ],
    "indicators": [{"id": "sum", "name": "Sum", "data_type": "DBL"}],
    "nodes": [{"id": "add1", "key": "numeric.add"}],
    "connections": [
        {"from": "a.value", "to": "add1.x"},
        {"from": "b.value", "to": "add1.y"},
        {"from": "add1.result", "to": "sum.value"},
    ],
    "behavior": "build_only",
    "provenance": ["examples/add-two-numbers.v1.json"],
}

_SAFETY_KEYWORDS = ("motor", "deploy", "firmware", "actuator", "drive the", "move the robot")

PLANNER_DEMO_NOTE = "offline template demo planner (deterministic, template-based, NOT AI)"
BUILDER_DEMO_NOTE = "offline mock demo builder (MOCK_ONLY, creates no .vi)"


@dataclass(frozen=True)
class LoadedPorts:
    """Ports handed to the main window plus honest provenance strings."""

    planner: PlannerPort
    builder: BuilderPort
    planner_source: str
    builder_source: str
    notes: tuple[str, ...] = field(default_factory=tuple)


class OfflineTemplatePlanner:
    """Small deterministic planner used when no real PlannerPort is available.

    Supported prompts (matched on lowercase keywords):

    - safety/hardware keywords → ``blocked`` (fail closed, no build).
    - add/sum/plus prompts → ``valid`` spec from the checked-in example template.
    - prompts containing "draft" or "unvalidated" → ``draft`` candidate.
    - anything else → ``blocked`` with an explanation that no model is configured.
    """

    name = PLANNER_DEMO_NOTE

    def plan(self, request: GenerationRequest) -> PlanResult:
        prompt = request.prompt.strip()
        lowered = prompt.lower()

        if any(keyword in lowered for keyword in _SAFETY_KEYWORDS):
            return PlanResult(
                status="blocked",
                diagnostics=(
                    "Safety gate: hardware-affecting requests are blocked in this demo. "
                    "No supervised hardware process exists, so nothing is planned for "
                    "motors, actuators or firmware.",
                ),
                provenance=(self.name,),
            )

        if "draft" in lowered or "unvalidated" in lowered:
            spec = _with_target(_ADD_TEMPLATE, request.target)
            return PlanResult(
                status="draft",
                spec=spec,
                diagnostics=(
                    "Offline template planner produced an UNVALIDATED candidate. "
                    "A draft is not buildable until validation passes.",
                ),
                provenance=(self.name,),
            )

        if any(word in lowered for word in ("add", "sum", "plus", "+")):
            spec = _with_target(_ADD_TEMPLATE, request.target)
            return PlanResult(
                status="valid",
                spec=spec,
                diagnostics=(
                    "Matched the checked-in add-two-numbers template. "
                    "Template-based planning, not model inference.",
                ),
                provenance=(self.name, "examples/add-two-numbers.v1.json"),
            )

        return PlanResult(
            status="blocked",
            diagnostics=(
                "The offline template planner cannot plan this request: it only knows a "
                "few templates. Start local Ollama and wait for Agent A's PlannerPort for "
                "model-backed planning.",
            ),
            provenance=(self.name,),
        )


class MockOnlyDemoBuilder:
    """Builder stand-in that reports ``mock_only`` and never produces a ``.vi``.

    It fails closed when called without approval, mirroring the real contract
    requirement that ``BuilderPort.build(..., approved=False)`` must refuse.
    """

    name = BUILDER_DEMO_NOTE

    def build(self, spec: Mapping[str, Any], *, approved: bool = False) -> BuildResult:
        job_id = uuid.uuid4().hex[:8]
        if not approved:
            return BuildResult(
                job_id=job_id,
                state="blocked",
                diagnostics=("Fail closed: the builder requires explicit user approval.",),
            )
        vi = spec.get("vi") if isinstance(spec, Mapping) else None
        name = vi.get("name", "unnamed") if isinstance(vi, Mapping) else "unnamed"
        return BuildResult(
            job_id=job_id,
            state="mock_only",
            validation_level="NONE",
            artifacts=(),
            diagnostics=(
                f"Simulated job report for '{name}'. No .vi file was created, no LabVIEW "
                "process was started, nothing was deployed to hardware.",
                "Real .vi generation requires a verified Windows LabVIEW 2019 builder.",
            ),
        )


def _with_target(spec: Mapping[str, Any], target: str) -> dict[str, Any]:
    """Return a deep-ish copy of the template spec with the requested target."""
    import copy

    result = copy.deepcopy(dict(spec))
    vi = result.get("vi")
    if isinstance(vi, dict):
        vi["target"] = target
    return result


def _try_factory(
    module_name: str, attr_names: tuple[str, ...]
) -> tuple[object | None, str]:
    """Import *module_name* and call the first zero-argument factory found."""
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:  # pragma: no cover - depends on other agents' code
        return None, f"{module_name} unavailable ({type(exc).__name__}: {exc})"
    for attr in attr_names:
        factory: Callable[[], object] | None = getattr(module, attr, None)
        if callable(factory):
            try:
                return factory(), f"{module_name}.{attr}()"
            except Exception as exc:  # pragma: no cover - defensive
                return None, (
                    f"{module_name}.{attr}() raised {type(exc).__name__}: {exc}"
                )
    return None, f"{module_name} exposes no {', '.join(attr_names)} factory yet"


def load_ports() -> LoadedPorts:
    """Resolve real ports when present, otherwise the labelled offline demo ports."""
    notes: list[str] = []

    planner, planner_source = _try_factory("labview_ai.core", ("create_planner",))
    if planner is None or not callable(getattr(planner, "plan", None)):
        planner = OfflineTemplatePlanner()
        notes.append(f"Planner fallback: {planner_source}. Planning uses {PLANNER_DEMO_NOTE}.")
        planner_source = PLANNER_DEMO_NOTE
    else:
        notes.append(f"Planner: {planner_source}.")

    builder, builder_source = _try_factory("labview_ai.bridge", ("create_builder",))
    if builder is None or not callable(getattr(builder, "build", None)):
        builder = MockOnlyDemoBuilder()
        notes.append(f"Builder fallback: {builder_source}. Builds use {BUILDER_DEMO_NOTE}.")
        builder_source = BUILDER_DEMO_NOTE
    else:
        notes.append(f"Builder: {builder_source}.")

    return LoadedPorts(
        planner=planner,  # type: ignore[arg-type]
        builder=builder,  # type: ignore[arg-type]
        planner_source=str(planner_source),
        builder_source=str(builder_source),
        notes=tuple(notes),
    )


def looks_like_reference(text: str) -> bool:
    """Tiny helper used by the transcript to flag paths/URLs as untrusted content."""
    return bool(re.search(r"(\bhttps?://|\.\./|/home/|[A-Za-z]:\\)", text))
