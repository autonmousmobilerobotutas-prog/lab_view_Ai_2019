"""Truthful status vocabulary for the desktop UI.

This module is the single source of truth for how shared-contract states are
worded. Its purpose is to make it hard for the UI to inflate a draft plan, a
``MOCK_ONLY`` job report or an unverified builder into a claim that a real
``.vi`` exists.

Nothing in this module may describe a simulated result as native generation.
"""
from __future__ import annotations

from labview_ai.contracts import (
    BuildResult,
    BuildState,
    PlanResult,
    PlanStatus,
    Target,
    ValidationLevel,
)

# --- Plan states (Agent A produces these) ------------------------------------

PLAN_STATUS_LABELS: dict[PlanStatus, str] = {
    "draft": "DRAFT — candidate plan, not validated, not buildable",
    "valid": "VALID — schema + semantic validation passed, buildable after approval",
    "blocked": "BLOCKED — rejected or missing required facts, not buildable",
}

PLAN_STATUS_SHORT: dict[PlanStatus, str] = {
    "draft": "DRAFT",
    "valid": "VALID",
    "blocked": "BLOCKED",
}

# --- Build states (Agent B produces these) -----------------------------------

BUILD_STATE_LABELS: dict[BuildState, str] = {
    "mock_only": "MOCK_ONLY — simulated job report, no native .vi",
    "queued": "QUEUED — accepted by the bridge, waiting for the builder",
    "building": "BUILDING — native builder reported work in progress (Windows only)",
    "completed": "COMPLETED — native builder finished; check the validation level",
    "failed": "FAILED — the build did not complete",
    "cancelled": "CANCELLED — software cancellation only, not an emergency stop",
    "blocked": "BLOCKED — the builder refused the job (fail closed)",
}

# --- Validation ladder (each rung needs independent evidence) -----------------

VALIDATION_LADDER: tuple[tuple[ValidationLevel, str], ...] = (
    ("NONE", "No native evidence yet"),
    ("SPEC_VALID", "Spec passed schema + semantic validation"),
    ("BUILT", "Native builder reported a produced VI"),
    ("LABVIEW_LOADABLE", "VI re-opened and inspected in LabVIEW 2019"),
    ("RUNNABLE", "VI executed on host without error"),
    ("FUNCTIONALLY_TESTED", "Functional test evidence recorded"),
    ("HARDWARE_VALIDATED", "Supervised hardware test evidence recorded"),
)

VALIDATION_LEVELS: tuple[ValidationLevel, ...] = tuple(level for level, _ in VALIDATION_LADDER)

MOCK_ONLY_EXPLANATION = (
    "MOCK_ONLY: the bridge simulated a job report only. No .vi file was created, "
    "no LabVIEW process was started, and nothing was sent to hardware."
)

CANCEL_EXPLANATION = (
    "Cancellation here is a software request only. It is not an emergency stop and "
    "it does not stop, brake or make safe any hardware."
)

PLATFORM_NATIVE_BUILD_NOTES: dict[str, str] = {
    "Linux": (
        "Native VI build: UNAVAILABLE on this platform. Linux runs planning and "
        "MOCK_ONLY simulation only; real .vi generation requires Windows LabVIEW 2019."
    ),
    "Windows": (
        "Native VI build: UNVERIFIED. It requires a LabVIEW 2019 builder that Agent B "
        "has demonstrated with M0 evidence; no such evidence is present yet."
    ),
}

TARGET_SUPPORT_NOTES: dict[Target, str] = {
    "host": (
        "host (My Computer): planning supported on every platform. Native build stays "
        "unavailable until a verified Windows LabVIEW 2019 builder exists."
    ),
    "myrio_rt": (
        "myrio_rt (myRIO RT): planning supported, build-only. Hardware output is blocked — "
        "no supervised hardware process exists, so motors are never driven from here."
    ),
}

# Phrases that must never appear when the UI describes a simulated (mock) result.
MOCK_ONLY_FORBIDDEN_CLAIMS: tuple[str, ...] = (
    ".vi file created",
    ".vi generated",
    "vi generated",
    "native vi produced",
    "real .vi created",
    "generated .vi file",
    "vi saved",
)


def plan_status_label(status: str) -> str:
    """Full user-facing label for a plan status (unknown values are shown verbatim)."""
    return PLAN_STATUS_LABELS.get(status, f"{status} — unknown plan status")  # type: ignore[arg-type]


def plan_status_short(status: str) -> str:
    return PLAN_STATUS_SHORT.get(status, str(status).upper())  # type: ignore[arg-type]


def build_state_label(state: str) -> str:
    return BUILD_STATE_LABELS.get(state, f"{state} — unknown build state")  # type: ignore[arg-type]


def validation_label(level: str) -> str:
    for name, description in VALIDATION_LADDER:
        if name == level:
            return f"{name} — {description}"
    return str(level)


def describe_plan(plan: PlanResult) -> str:
    """One-line summary of a plan result without any build claim."""
    return plan_status_label(plan.status)


def describe_build(result: BuildResult) -> str:
    """One-line summary of a build result that never overstates mock output."""
    lines = [build_state_label(result.state)]
    if result.state == "mock_only":
        lines.append(MOCK_ONLY_EXPLANATION)
    if result.artifacts:
        lines.append("Artifacts: " + ", ".join(result.artifacts))
    else:
        lines.append("Artifacts: none")
    return "\n".join(lines)


def target_support_note(target: str) -> str:
    return TARGET_SUPPORT_NOTES.get(target, f"{target}: unknown target")  # type: ignore[arg-type]


def platform_native_build_note(system: str) -> str:
    return PLATFORM_NATIVE_BUILD_NOTES.get(
        system,
        f"Native VI build: UNVERIFIED on {system}. Only Windows LabVIEW 2019 is a candidate platform.",
    )


def claim_violations(text: str) -> list[str]:
    """Return forbidden native-generation phrases found in *text*.

    Used by tests to prove that ``MOCK_ONLY`` output is never presented as a
    real generated ``.vi``.
    """
    lowered = text.lower()
    return [claim for claim in MOCK_ONLY_FORBIDDEN_CLAIMS if claim.lower() in lowered]
