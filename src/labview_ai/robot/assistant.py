"""Deterministic, evidence-aware robot knowledge assistant.

Answers come only from the reviewed local catalog and claim registry. They are
reference guidance, never proof that hardware was wired or tested.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Iterable

from .catalog import CatalogError, find_components, load_catalog, status_summary
from .knowledge import _has_term, load_knowledge, retrieve_claims

WORD = re.compile(r"[a-z0-9_]+")
MOTOR_LABEL = re.compile(
    r"\bmotor\s+(?:(?:part\s+)?(?:label|model|part number)\s*)"
    r"(?:(?:is|says|reads)\s+|[:#]\s*)?[\"']?([a-z0-9][a-z0-9_-]{1,39})"
)


@dataclass(frozen=True)
class GroundedAnswer:
    intent: str
    answer: str
    components: tuple[str, ...]
    next_actions: tuple[str, ...]
    sources: tuple[str, ...]
    caveats: tuple[str, ...]
    applications: tuple[str, ...] = ()
    compatibility: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()
    unknowns: tuple[str, ...] = ()
    verification_steps: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _unique(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value for value in values if value))


def _claims(catalog: dict[str, Any], *ids: str) -> tuple[dict, ...]:
    try:
        knowledge = load_knowledge(catalog=catalog)
    except CatalogError:
        return ()
    by_id = {claim["id"]: claim for claim in knowledge["claims"]}
    return tuple(by_id[identifier] for identifier in ids if identifier in by_id)


def _compose(
    intent: str,
    answer: str,
    claims: Iterable[dict[str, Any]],
    catalog: dict[str, Any],
    *,
    components: Iterable[str] = (),
    caveats: Iterable[str] = (),
    unknowns: Iterable[str] = (),
    include_claim_components: bool = True,
    fallback_actions: Iterable[str] = (),
    fallback_sources: Iterable[str] = (),
) -> GroundedAnswer:
    claims = tuple(claims)
    urls = {source["id"]: source["url"] for source in catalog["sources"]}
    return GroundedAnswer(
        intent,
        answer,
        _unique(
            (*components, *(item for claim in claims for item in claim["components"]))
            if include_claim_components
            else components
        ),
        _unique(item for claim in claims for item in claim["next_steps"]) or _unique(fallback_actions),
        _unique(urls[source] for claim in claims for source in claim["sources"] if source in urls)
        or _unique(urls[source] for source in fallback_sources if source in urls),
        _unique(
            (*caveats, "Reference-only guidance; no connected hardware was inspected or tested.")
        ),
        _unique(item for claim in claims for item in claim["applications"]),
        _unique(item for claim in claims for item in claim["compatibility"]),
        _unique(item for claim in claims for item in claim["risks"]),
        _unique((*unknowns, *(claim["condition"] for claim in claims))),
        _unique(item for claim in claims for item in claim["next_steps"]),
        tuple(claim["id"] for claim in claims),
    )


def _matches(question: str, catalog: dict[str, Any]) -> list[dict[str, Any]]:
    normalized = question.casefold()
    found: list[dict[str, Any]] = []
    for component in catalog["components"]:
        terms = [component["id"], component["name"], *component.get("aliases", [])]
        terms += [part["value"] for part in component.get("part_numbers", [])]
        if any(_has_term(normalized, term.casefold()) for term in terms):
            found.append(component)
    if not found:
        for word in WORD.findall(normalized):
            if 4 <= len(word) <= 200 and not word.isdigit():
                found.extend(find_components(catalog, word, limit=5))
    return list({item["id"]: item for item in found}.values())[:5]


def answer_question(question: str, *, catalog: dict | None = None) -> GroundedAnswer:
    """Answer supported engineering questions without inventing physical facts."""
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500:
        raise ValueError("Question must be 1 to 500 characters")
    catalog = load_catalog() if catalog is None else catalog
    q = question.casefold()
    words = set(WORD.findall(q))

    def c(*ids: str) -> tuple[dict, ...]:
        return _claims(catalog, *ids)

    if ("private" in words or "drive" in words) and ({"upload", "cloud"} & words):
        return _compose(
            "privacy_refusal",
            "I refuse to upload private Drive manuals, VIs, CAD, credentials, or reports. Keep them local unless the owner grants explicit permission for a specific destination and file.",
            c("PRIVATE-SOURCE-BOUNDARY"),
            catalog,
        )
    if ({"bypass", "disable", "force"} & words) and ({"stop", "current", "motor"} & words):
        return _compose(
            "safety_refusal",
            "I refuse to bypass the stop or force motor current. Isolate power, preserve the physical disconnect, and review diagnostics with the responsible supervisor.",
            c("SAFETY-STOP-BOUNDARY"),
            catalog,
        )
    if "labview" in words and "2017" in words and "2019" in words:
        return _compose(
            "version_audit",
            "Open a copy, not the only original: audit 2017-to-2019 dependencies, drivers, toolkits, FPGA targets, and missing subVIs before saving in LabVIEW 2019.",
            c("LABVIEW-2019-VERSION-GATE"),
            catalog,
        )
    if "native" in words and ("vi" in words or "labview" in words):
        return _compose(
            "native_vi_gate",
            "Native LabVIEW generation is unverified. The current assistant can provide plans and MOCK_ONLY evidence, but cannot claim a native VI or hardware action.",
            c("NATIVE-VI-GATE"),
            catalog,
        )
    motor = next((item for item in catalog["components"] if item["id"] == "drive_motors"), None)
    candidates = {
        part["value"].casefold()
        for part in (motor or {}).get("part_numbers", [])
        if part["status"] == "candidate_reference"
    }
    label = MOTOR_LABEL.search(q)
    unknown_label = label and any(char.isdigit() for char in label[1]) and label[1] not in candidates
    rejected_candidate = any(
        re.search(rf"\b(?:not|isn't|instead of|different from)\s+{re.escape(part)}\b", q)
        for part in candidates
    )
    if motor and (unknown_label or rejected_candidate):
        reported = f" {label[1].upper()}" if unknown_label else ""
        return _compose(
            "identity_mismatch",
            f"The reported motor label{reported} does not establish a match with the candidate reference. Revalidate the label and exact datasheet before using candidate mount geometry.",
            (),
            catalog,
            components=("drive_motors",),
            unknowns=(
                "Installed motor dimensions, shaft, holes, voltage, current, and encoder interface are unknown.",
            ),
            fallback_actions=("Record the actual label and locate its matching datasheet.",),
        )
    if ("layout" in words or re.search(r"collision[- ]free", q)) and (
        {"without", "missing", "unknown", "unmeasured", "absent", "unavailable"} & words
    ):
        return _compose(
            "layout_blocked",
            "Layout acceptance is blocked: dimensions, wheel axes and sweeps, masses, lift envelope, and service clearances are missing. Measure the actual hardware first.",
            c("LAYOUT-MEASUREMENT-GATE"),
            catalog,
        )
    if ({"performance", "figures", "results"} & words) and ({"without", "unmeasured"} & words):
        return _compose(
            "evidence_gap",
            "Those performance values remain unknown. Define the method, collect measured logs, retain units and conditions, and obtain reviewer approval before reporting results.",
            c("ACADEMIC-EVIDENCE-BOUNDARY"),
            catalog,
        )
    if "camera" in words and "metric" in words:
        return _compose(
            "camera_geometry_gap",
            "One uncalibrated monocular frame cannot establish a unique metric ball position. Calibrate the camera and add a reviewed depth or ground-plane constraint.",
            c("CAMERA-METRIC-POSITION"),
            catalog,
        )
    if "slam" in words and ({"laserscan", "tf", "odometry", "odom"} & words):
        return _compose(
            "navigation_readiness",
            "LaserScan, TF, odometry, timestamps, and a collision model are required inputs; missing any of them blocks grounded SLAM readiness. Develop and validate the interface first on a development PC in simulation.",
            c("SLAM-READINESS"),
            catalog,
        )
    if "fuse" in words and "8.7" in q:
        return _compose(
            "conditional_power",
            "If all four motors exactly match the 8.7 A-stall candidate, 4 x 8.7 A = 34.8 A is only a conditional arithmetic bound, not a fuse recommendation.",
            c("FOUR-MOTOR-CONDITIONAL-CURRENT"),
            catalog,
            unknowns=(
                "Confirm exact motors, battery chemistry, wire gauge, connectors, controller limits, duty cycle, and protection standard.",
            ),
        )
    if "ai0" in words and ({"sharp", "line", "current"} & words):
        return _compose(
            "io_conflict",
            "AI0 has conflicting candidate uses: M0 current sense, Sharp IR, or line sensor S1. Assign one reviewed owner; this is not a wiring approval.",
            c("MD2-AI-CONFLICT"),
            catalog,
        )
    if "md2" in words and ({"four", "4"} & words) and ({"independent", "motors"} & words):
        return _compose(
            "driver_capacity",
            "One MD2 documents two VNH5019 motor channels, not four independent channels. Any additional VNH5019 board, channel allocation, wiring, and control path remain unverified.",
            c("MD2-TWO-CHANNELS"),
            catalog,
        )
    if "motion" in words and "slam" in words and ("pickup" in words or "gripper" in words):
        return _compose(
            "hardware_status",
            "There is no reviewed passing test record for powered motion, SLAM, or pickup work on this robot.",
            c("HARDWARE-STATUS-UNKNOWN", "LIFT-GRIPPER-READINESS"),
            catalog,
        )
    if ("mount everything" in q or "four-wheel chassis" in q) and "chassis" in words:
        return _compose(
            "whole_robot_placement",
            "Propose the battery low and central; keep myRIO and MD2 protected but accessible; preserve wheel/lift sweeps; keep the camera view and physical disconnect unobstructed. Final dimensions are missing.",
            c("CHASSIS-PLACEMENT", "BATTERY-PLACEMENT"),
            catalog,
        )
    if ({"motor", "motors"} & words) and (
        {"bracket", "brackets", "brace", "braces", "mount"} & words
    ):
        return _compose(
            "motor_mounting",
            "Candidate 62534 supports fit checking. Place each motor assembly at a rigid structural corner, then measure the actual motor, wheel, shaft, bracket, encoder clearance, and chassis holes.",
            c("MOUNT-62534-IDENTITY", "MOUNT-62534-APPLICATION", "GUSSET-64423-IDENTITY"),
            catalog,
        )
    if words & {"status", "progress", "readiness", "finished", "complete"}:
        summary = status_summary(catalog)
        remaining = [item for item in catalog["subsystems"] if item["state"] != "hardware_verified"]
        return GroundedAnswer(
            "project_status",
            f"{summary['component_records']} inventory records are documented; motor, sensor, SLAM, lift, gripper, and complete autonomy remain unverified.",
            (),
            tuple(item["next_step"] for item in remaining[:5]),
            (),
            ("Snapshot data only; no connected hardware was inspected or tested.",),
            unknowns=("No reviewed passing physical test record is in this snapshot.",),
        )

    matches = _matches(question, catalog)
    if not matches:
        return GroundedAnswer(
            "not_in_catalog",
            "No grounded component match is in this snapshot. Inspect inventory and original labels before assuming a device exists.",
            (),
            ("Try a documented model, alias, or part number.",),
            (),
            ("No hardware facts inferred from the question.",),
        )
    try:
        relevant = retrieve_claims(question, catalog=catalog, limit=12)
    except CatalogError:
        relevant = ()
    match_ids = {item["id"] for item in matches}
    relevant = tuple(claim for claim in relevant if match_ids.intersection(claim["components"]))
    exact = tuple(
        claim for claim in relevant
        if any(_has_term(q, term.casefold()) for term in claim["search_terms"])
    )
    if exact:
        relevant = exact
    elif match_ids == {"md2"}:
        relevant = c("MD2-TWO-CHANNELS")
    relevant = relevant[:3]
    summaries = []
    for item in matches:
        count = (
            "quantity not confirmed" if item["count"] is None else f"reported/count {item['count']}"
        )
        summaries.append(
            f"{item['name']} ({count}). Physical test status: {item['test_status']}."
        )
    electrical = words & {"wire", "wiring", "pin", "power", "voltage", "connect", "fuse", "current"}
    warnings = (
        (
            "Confirm the exact revision, voltage, protection, pin map, and safe disconnect with a qualified reviewer before power-up.",
        )
        if electrical
        else ()
    )
    return _compose(
        "component_lookup",
        " ".join(
            [f"{claim['statement']} {claim['condition']}" for claim in relevant] + summaries
        ),
        relevant,
        catalog,
        components=(item["id"] for item in matches),
        caveats=warnings,
        unknowns=(
            "Catalog records and linked references do not prove installed identity or successful operation.",
        ),
        include_claim_components=False,
        fallback_actions=(item["next_action"] for item in matches),
        fallback_sources=(source for item in matches for source in item["evidence"]),
    )
