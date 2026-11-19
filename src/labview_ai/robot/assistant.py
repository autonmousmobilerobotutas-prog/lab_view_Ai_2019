"""Grounded offline whole-robot question helper.

This is deterministic reference lookup, NOT an AI model, and is intentionally
restricted to statements in the reviewed local catalog. No controller access.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .catalog import find_components, load_catalog, status_summary

WORD = re.compile(r"[a-z0-9_]+")
ALIASES = {
    "myrio": "myrio",
    "ni": "myrio",
    "md2": "md2",
    "vnh5019": "vnh5019",
    "pi5": "raspberry_pi_5",
    "raspberry": "raspberry_pi_5",
    "imu": "imu_navx",
    "navx": "imu_navx",
    "wheels": "omni_wheels",
    "wheel": "omni_wheels",
    "motor": "drive_motors",
    "motors": "drive_motors",
    "encoders": "encoder_set",
    "encoder": "encoder_set",
    "camera": "webcam",
    "webcam": "webcam",
    "arm": "upright_frame",
    "gripper": "gripper",
    "ultrasonic": "ultrasonic",
    "ir": "infrared",
    "lidar": "lidar",
    "ros2": "ros2_jazzy",
    "ros": "ros2_jazzy",
    "labview": "labview2019",
}


@dataclass(frozen=True)
class GroundedAnswer:
    intent: str
    answer: str
    components: tuple[str, ...]
    next_actions: tuple[str, ...]
    sources: tuple[str, ...]
    caveats: tuple[str, ...]

    def to_dict(self) -> dict:
        return asdict(self)


def answer_question(question: str, *, catalog: dict | None = None) -> GroundedAnswer:
    """Answer supported component/status questions without invented facts."""
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500:
        raise ValueError("Question must be 1 to 500 characters")
    catalog = load_catalog() if catalog is None else catalog
    words = set(WORD.findall(question.casefold()))
    if words & {"status", "progress", "readiness", "finished", "complete"}:
        summary = status_summary(catalog)
        remaining = [s for s in catalog["subsystems"] if s["state"] != "hardware_verified"]
        return GroundedAnswer(
            "project_status",
            f"{summary['component_records']} inventory records are documented; "
            "the chassis and upright are prototype-observed, while motor/sensor function "
            "and complete autonomy remain unverified. This is not a live robot diagnostic.",
            tuple(),
            tuple(s["next_step"] for s in remaining[:5]),
            tuple(),
            ("Snapshot data only; no connected hardware was inspected or tested.",),
        )
    matching_ids = {ALIASES[word] for word in words if word in ALIASES}
    matches = [c for c in catalog["components"] if c["id"] in matching_ids]
    # Also support explicit name and subsystem fragments, but never infer unseen properties.
    if not matches:
        for word in words:
            if len(word) >= 4:
                matches.extend(find_components(catalog, word, limit=5))
    seen: set[str] = set()
    unique = []
    for c in matches:
        if c["id"] not in seen:
            seen.add(c["id"])
            unique.append(c)
    unique = unique[:5]
    if not unique:
        return GroundedAnswer(
            "not_in_catalog",
            "No grounded component match is in this snapshot. Inspect the inventory "
            "and original kit labels before assuming a device exists.",
            tuple(),
            ("Try a model name such as myRIO, MD2, navX, webcam, wheel or encoder.",),
            tuple(),
            ("No hardware facts inferred from the question.",),
        )
    by_id = {s["id"]: s["url"] for s in catalog["sources"]}
    source_links = []
    for comp in unique:
        for identifier in comp["evidence"]:
            url = by_id[identifier]
            if url not in source_links:
                source_links.append(url)
    summary_lines = []
    for comp in unique:
        count = "quantity not confirmed" if comp["count"] is None else f"reported/count {comp['count']}"
        summary_lines.append(
            f"{comp['name']}: {count}; evidence={comp['state']}; "
            f"test={comp['test_status']}; model={comp['model_status']}"
        )
    warnings = ["Linked technical references and team reports are not verified wiring or test results."]
    if words & {"wire", "wiring", "pin", "power", "voltage", "connect", "fuse", "current"}:
        warnings.append(
            "For electrical actions: confirm exact board revision, voltages, pin map, "
            "protection and safe disconnect with a qualified reviewer before power-up."
        )
    return GroundedAnswer(
        "component_lookup",
        " | ".join(summary_lines),
        tuple(c["id"] for c in unique),
        tuple(c["next_action"] for c in unique),
        tuple(source_links),
        tuple(warnings),
    )
