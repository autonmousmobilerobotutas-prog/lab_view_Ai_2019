"""Local-only evidence-aware robotics inventory.

This is a *read-only* assistant knowledge surface. It never probes attached
hardware, uses the network, changes LabVIEW projects or writes motor outputs.
"""
from __future__ import annotations

import json
import re
from datetime import date
from importlib.resources import files
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

MAX_CATALOG_BYTES = 256 * 1024
SUPPORTED_STATES = frozenset({
    "observed_photo", "user_reported", "proposed", "target_stack", "reference_located",
})
SUPPORTED_TEST_STATES = frozenset({"unverified", "not_started", "passed", "failed"})
SUPPORTED_PART_NUMBER_STATES = frozenset({"reported", "candidate_reference"})
_ID = re.compile(r"^[a-z][a-z0-9_]{1,59}$")
_EVIDENCE_ID = re.compile(r"^[A-Z][A-Z0-9_-]{2,31}$")


class CatalogError(ValueError):
    """Malformed or unverifiable inventory metadata."""


def _nonempty(value: Any, limit: int = 1024) -> bool:
    return isinstance(value, str) and 0 < len(value.strip()) <= limit


def validate_catalog(doc: Any) -> dict[str, Any]:
    """Reject duplicate IDs, dangling citations and misleading test assertions.

    A catalog can describe evidence of a passed test, but the mere assertion is
    not a substitute for a reviewed verification record. The supplied snapshot
    deliberately records only 'unverified' and 'not_started'.
    """
    if not isinstance(doc, dict) or doc.get("schema_version") != "robot-kit-inventory/v1":
        raise CatalogError("Unsupported robot-kit-inventory schema")
    if not _nonempty(doc.get("project"), 200):
        raise CatalogError("Project name required")
    try:
        date.fromisoformat(doc["snapshot_date"])
    except (KeyError, TypeError, ValueError) as exc:
        raise CatalogError("Invalid snapshot_date") from exc
    sources = doc.get("sources")
    components = doc.get("components")
    subsystems = doc.get("subsystems")
    if not isinstance(sources, list) or not 1 <= len(sources) <= 200:
        raise CatalogError("Expected 1-200 evidence sources")
    if not isinstance(components, list) or not 1 <= len(components) <= 300:
        raise CatalogError("Expected 1-300 components")
    if not isinstance(subsystems, list) or not 1 <= len(subsystems) <= 40:
        raise CatalogError("Expected 1-40 subsystems")

    source_ids: set[str] = set()
    for src in sources:
        if not isinstance(src, dict):
            raise CatalogError("Source must be a mapping")
        identifier = src.get("id")
        if not isinstance(identifier, str) or not _EVIDENCE_ID.fullmatch(identifier):
            raise CatalogError("Invalid source ID")
        if identifier in source_ids:
            raise CatalogError(f"Duplicate source ID: {identifier}")
        source_ids.add(identifier)
        url = src.get("url")
        if not isinstance(url, str) or not url.startswith("https://") or len(url) > 2048:
            raise CatalogError(f"Source {identifier} must have a bounded HTTPS link")
        try:
            host = urlsplit(url)
            if not host.hostname or host.username or host.password:
                raise ValueError("missing host or embedded credentials")
        except ValueError as exc:
            raise CatalogError(f"Invalid source URL: {identifier}") from exc
        if not _nonempty(src.get("title"), 200) or not _nonempty(src.get("kind"), 60):
            raise CatalogError(f"Source title/kind missing: {identifier}")

    seen: set[str] = set()
    seen_aliases: set[str] = set()
    seen_part_numbers: set[str] = set()
    identity_owners: dict[str, str] = {}
    for component in components:
        if not isinstance(component, dict):
            raise CatalogError("Component must be a mapping")
        identifier = component.get("id")
        if not isinstance(identifier, str) or not _ID.fullmatch(identifier):
            raise CatalogError("Invalid component ID")
        if identifier in seen:
            raise CatalogError(f"Duplicate component: {identifier}")
        seen.add(identifier)
        if component.get("state") not in SUPPORTED_STATES:
            raise CatalogError(f"Invalid provenance state: {identifier}")
        if component.get("test_status") not in SUPPORTED_TEST_STATES:
            raise CatalogError(f"Invalid test status: {identifier}")
        count = component.get("count")
        if count is not None and (type(count) is not int or not 0 < count < 10000):
            raise CatalogError(f"Count must be a positive integer or null: {identifier}")
        for key in ("name", "subsystem", "model_status", "next_action"):
            if not _nonempty(component.get(key)):
                raise CatalogError(f"Missing {key}: {identifier}")
        aliases = component.get("aliases", [])
        if not isinstance(aliases, list) or len(aliases) > 30:
            raise CatalogError(f"Invalid component aliases: {identifier}")
        for alias in aliases:
            if not _nonempty(alias, 100):
                raise CatalogError(f"Invalid component alias: {identifier}")
            normalized = alias.casefold().strip()
            if normalized in seen_aliases:
                raise CatalogError(f"Duplicate component alias: {alias}")
            seen_aliases.add(normalized)
        part_numbers = component.get("part_numbers", [])
        if not isinstance(part_numbers, list) or len(part_numbers) > 20:
            raise CatalogError(f"Invalid part number list: {identifier}")
        for part_number in part_numbers:
            if (
                not isinstance(part_number, dict)
                or not _nonempty(part_number.get("value"), 100)
                or part_number.get("status") not in SUPPORTED_PART_NUMBER_STATES
            ):
                raise CatalogError(f"Invalid part number record: {identifier}")
            normalized = part_number["value"].casefold().strip()
            if normalized in seen_part_numbers:
                raise CatalogError(f"Duplicate part number: {part_number['value']}")
            seen_part_numbers.add(normalized)
        for value in (identifier, component["name"], *aliases,
                      *(part["value"] for part in part_numbers)):
            normalized = " ".join(value.casefold().split())
            owner = identity_owners.setdefault(normalized, identifier)
            if owner != identifier:
                raise CatalogError(f"Conflicting component identity: {value}")
        citations = component.get("evidence")
        if (not isinstance(citations, list) or not citations or
                any(src not in source_ids for src in citations)):
            raise CatalogError(f"Unknown or missing evidence source: {identifier}")
        if component["test_status"] == "passed":
            raise CatalogError(
                f"Passed tests require a separate validated test register: {identifier}"
            )

    subsystem_ids: set[str] = set()
    for subsystem in subsystems:
        if not isinstance(subsystem, dict):
            raise CatalogError("Subsystem must be a mapping")
        identifier = subsystem.get("id")
        if not isinstance(identifier, str) or not _ID.fullmatch(identifier):
            raise CatalogError("Invalid subsystem ID")
        if identifier in subsystem_ids:
            raise CatalogError(f"Duplicate subsystem: {identifier}")
        subsystem_ids.add(identifier)
        for key in ("name", "state", "required_gate", "next_step"):
            if not _nonempty(subsystem.get(key)):
                raise CatalogError(f"Invalid subsystem field {key}: {identifier}")
    return doc


def load_catalog(path: str | Path | None = None) -> dict[str, Any]:
    """Load from packaged default or an explicitly chosen local JSON file."""
    if path is None:
        resource = files("labview_ai.robot").joinpath("kit_inventory.json")
        raw = resource.read_bytes()
    else:
        target = Path(path).expanduser()
        if not target.is_file():
            raise CatalogError("Catalog path is not a file")
        if target.stat().st_size > MAX_CATALOG_BYTES:
            raise CatalogError("Catalog exceeds 256 KiB")
        raw = target.read_bytes()
    if len(raw) > MAX_CATALOG_BYTES:
        raise CatalogError("Catalog exceeds 256 KiB")
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise CatalogError("Catalog must be valid UTF-8 JSON") from exc
    return validate_catalog(doc)


def find_components(
    catalog: dict[str, Any], query: str, *, limit: int = 30
) -> list[dict[str, Any]]:
    """Case-insensitive local lookup; no information is sent to a model."""
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 200:
        raise ValueError("Query must have 1-200 characters")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100")
    needle = query.casefold().strip()
    matches = []
    for component in catalog["components"]:
        searchable = [
            str(component.get(key, ""))
            for key in ("id", "subsystem", "name", "state", "model_status")
        ]
        searchable.extend(str(alias) for alias in component.get("aliases", []))
        searchable.extend(
            str(part_number.get("value", ""))
            for part_number in component.get("part_numbers", [])
            if isinstance(part_number, dict)
        )
        if needle in " ".join(searchable).casefold():
            matches.append(component)
    return matches[:limit]


def component_gaps(catalog: dict[str, Any]) -> list[dict[str, str]]:
    """List next actions without inventing verification or wiring details."""
    return [
        {
            "component_id": component["id"],
            "state": component["state"],
            "test_status": component["test_status"],
            "next_action": component["next_action"],
        }
        for component in catalog["components"]
        if component["test_status"] != "passed"
    ]


def status_summary(catalog: dict[str, Any]) -> dict[str, Any]:
    by_state: dict[str, int] = {}
    for item in catalog["components"]:
        by_state[item["state"]] = by_state.get(item["state"], 0) + 1
    return {
        "snapshot_date": catalog["snapshot_date"],
        "project": catalog["project"],
        "component_records": len(catalog["components"]),
        "subsystem_records": len(catalog["subsystems"]),
        "evidence_sources": len(catalog["sources"]),
        "by_provenance": dict(sorted(by_state.items())),
        "hardware_tests_claimed_passed": 0,
        "note": "Inventory is an evidence-linked snapshot, not proof of live hardware.",
    }
