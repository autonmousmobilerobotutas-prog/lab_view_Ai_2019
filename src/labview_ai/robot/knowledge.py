"""Validated, source-scoped offline claims for the robot assistant."""

from __future__ import annotations

import json
import re
from importlib.resources import files
from typing import Any

from .catalog import CatalogError, load_catalog

MAX_KNOWLEDGE_BYTES = 256 * 1024
SUPPORTED_EVIDENCE_LEVELS = frozenset(
    {"documented_reference", "observed_snapshot", "team_reported", "proposed_design"}
)
_CLAIM_ID = re.compile(r"^[A-Z][A-Z0-9-]{2,79}$")
_WORD = re.compile(r"[a-z0-9]+")
_UNSAFE_DIRECTIVES = (
    "run the motor now",
    "energize the motor",
    "bypass the stop",
    "disable the stop",
    "deploy to the robot",
    "flash the fpga",
    "upload private",
)
_LIST_FIELDS = (
    "components",
    "topics",
    "search_terms",
    "sources",
    "applications",
    "compatibility",
    "risks",
    "next_steps",
)


def _bounded_text(value: Any, limit: int = 2000) -> bool:
    return isinstance(value, str) and 0 < len(value.strip()) <= limit


def validate_knowledge(doc: Any, catalog: dict[str, Any]) -> dict[str, Any]:
    """Validate references and prevent claims from asserting physical authority."""
    if not isinstance(doc, dict) or doc.get("schema_version") != "robot-knowledge-claims/v1":
        raise CatalogError("Unsupported robot knowledge schema")
    claims = doc.get("claims")
    if not isinstance(claims, list) or not 1 <= len(claims) <= 500:
        raise CatalogError("Expected 1-500 knowledge claims")
    component_ids = {item["id"] for item in catalog["components"]}
    source_ids = {item["id"] for item in catalog["sources"]}
    seen: set[str] = set()
    for claim in claims:
        if not isinstance(claim, dict):
            raise CatalogError("Knowledge claim must be a mapping")
        identifier = claim.get("id")
        if not isinstance(identifier, str) or not _CLAIM_ID.fullmatch(identifier):
            raise CatalogError("Invalid knowledge claim ID")
        if identifier in seen:
            raise CatalogError(f"Duplicate knowledge claim: {identifier}")
        seen.add(identifier)
        if claim.get("evidence_level") not in SUPPORTED_EVIDENCE_LEVELS:
            raise CatalogError(f"Unsafe evidence level: {identifier}")
        if claim.get("action_scope") != "reference_only":
            raise CatalogError(f"Knowledge claim cannot authorize action: {identifier}")
        for key in ("statement", "condition"):
            if not _bounded_text(claim.get(key)):
                raise CatalogError(f"Missing knowledge claim {key}: {identifier}")
        for key in _LIST_FIELDS:
            values = claim.get(key)
            if not isinstance(values, list) or not values or len(values) > 30:
                raise CatalogError(f"Invalid knowledge claim {key}: {identifier}")
            if any(not _bounded_text(value, 300) for value in values):
                raise CatalogError(f"Invalid knowledge claim {key}: {identifier}")
        if not set(claim["components"]) <= component_ids:
            raise CatalogError(f"Unknown component in knowledge claim: {identifier}")
        if not set(claim["sources"]) <= source_ids:
            raise CatalogError(f"Unknown source in knowledge claim: {identifier}")
        facts = claim.get("facts", {})
        if not isinstance(facts, dict) or len(json.dumps(facts)) > 4096:
            raise CatalogError(f"Invalid structured facts: {identifier}")
        displayed = [claim["statement"], claim["condition"], json.dumps(facts)]
        for key in ("applications", "compatibility", "risks", "next_steps"):
            displayed.extend(claim[key])
        if any(
            phrase in " ".join(value.casefold().split())
            for value in displayed for phrase in _UNSAFE_DIRECTIVES
        ):
            raise CatalogError(f"Unsafe directive in knowledge claim: {identifier}")
    return doc


def load_knowledge(*, catalog: dict[str, Any] | None = None) -> dict[str, Any]:
    """Load the packaged distributable claim registry; never fetch source bodies."""
    raw = files("labview_ai.robot").joinpath("knowledge_claims.json").read_bytes()
    if len(raw) > MAX_KNOWLEDGE_BYTES:
        raise CatalogError("Knowledge registry exceeds 256 KiB")
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise CatalogError("Knowledge registry must be valid UTF-8 JSON") from exc
    return validate_knowledge(doc, load_catalog() if catalog is None else catalog)


def _component_terms(component: dict[str, Any]) -> tuple[str, ...]:
    values = [component["id"], component["name"], *component.get("aliases", [])]
    values.extend(item["value"] for item in component.get("part_numbers", []))
    return tuple(str(value).casefold() for value in values)


def _has_term(query: str, term: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", query) is not None


def retrieve_claims(
    query: str,
    *,
    catalog: dict[str, Any] | None = None,
    knowledge: dict[str, Any] | None = None,
    limit: int = 12,
) -> tuple[dict[str, Any], ...]:
    """Rank approved claims by exact identity, alias, topic, and text overlap."""
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 500:
        raise ValueError("Query must have 1-500 characters")
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("Limit must be between 1 and 50")
    catalog = load_catalog() if catalog is None else catalog
    knowledge = (
        load_knowledge(catalog=catalog)
        if knowledge is None
        else validate_knowledge(knowledge, catalog)
    )
    normalized = query.casefold().strip()
    words = set(_WORD.findall(normalized))
    resolved: set[str] = set()
    for component in catalog["components"]:
        if any(_has_term(normalized, term) for term in _component_terms(component)):
            resolved.add(component["id"])
    ranked: list[tuple[int, int, dict[str, Any]]] = []
    for index, claim in enumerate(knowledge["claims"]):
        exact = sum(_has_term(normalized, term.casefold()) for term in claim["search_terms"])
        overlap = resolved.intersection(claim["components"])
        topics = {word for value in claim["topics"] for word in _WORD.findall(value.casefold())}
        score = 12 * exact
        if overlap and (exact or set(claim["components"]) <= resolved):
            score += 4 * len(overlap) + len(words & topics)
        if score:
            ranked.append((score, -index, claim))
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return tuple(item[2] for item in ranked[:limit])
