"""Schema and semantic validation for the declarative VI spec.

Validation is deliberately independent of the UI: the bridge re-validates the
spec before it writes a job, and the Windows dispatcher is expected to
re-validate the persisted manifest and spec again.  Nothing here creates a VI
or calls LabVIEW.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from labview_ai import resources

from .errors import SpecValidationError
from .registry import (
    BUILDER_SUPPORTED_TARGETS,
    NODE_REGISTRY,
    REGISTRY_REVISION,
    SUPPORTED_TARGETS,
    get_node,
)
from .util import canonical_json_bytes, sha256_hex, truncate

MAX_SPEC_BYTES = 256 * 1024
MAX_SCHEMA_ERRORS = 25
SCHEMA_RELATIVE = Path("schemas/vi-spec.v1.schema.json")

_VALIDATOR_CACHE: dict[str, tuple[Any, dict[str, Any]]] = {}


@dataclass(frozen=True, slots=True)
class SpecValidation:
    ok: bool
    spec: dict[str, Any] | None
    sha256: str | None
    vi_name: str | None
    target: str | None
    diagnostics: tuple[str, ...]
    node_keys: tuple[str, ...]
    unverified_native_nodes: tuple[str, ...]

    def raise_for_errors(self) -> None:
        if not self.ok:
            raise SpecValidationError(
                "VI spec failed validation", diagnostics=self.diagnostics
            )


def default_schema_path() -> Path | None:
    """Find the frozen schema relative to an editable or installed package."""

    packaged = Path(resources.__file__).parent / "vi-spec.v1.schema.json"
    if packaged.is_file():
        return packaged
    for parent in Path(__file__).resolve().parents:
        candidate = parent / SCHEMA_RELATIVE
        if candidate.is_file():
            return candidate
    return None


def clear_schema_cache() -> None:
    _VALIDATOR_CACHE.clear()


def _load_validator(schema_path: Path | None) -> tuple[Any | None, tuple[str, ...]]:
    if schema_path is None:
        return None, (
            "SCHEMA_UNAVAILABLE: schemas/vi-spec.v1.schema.json could not be located; "
            "the bridge fails closed without it",
        )
    try:
        key = str(schema_path.resolve())
        if key in _VALIDATOR_CACHE:
            return _VALIDATOR_CACHE[key]
        raw = schema_path.read_bytes()
        if len(raw) > 512 * 1024:
            return None, ("SCHEMA_UNAVAILABLE: schema file is unreasonably large",)
        schema = json.loads(raw.decode("utf-8"))
        import jsonschema

        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        _VALIDATOR_CACHE[key] = (validator, schema)
        return validator, schema
    except ImportError:
        return None, (
            "SCHEMA_UNAVAILABLE: the jsonschema package is not installed; "
            "refusing to queue an unvalidated spec",
        )
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        return None, (f"SCHEMA_UNAVAILABLE: {truncate(str(exc), 200)}",)
    except Exception as exc:  # jsonschema.SchemaError and similar
        return None, (f"SCHEMA_UNAVAILABLE: invalid schema ({truncate(str(exc), 200)})",)


def _looks_like_mapping(value: Any) -> bool:
    return isinstance(value, Mapping)


def _safe_str(spec: Mapping[str, Any], *path: str) -> str | None:
    current: Any = spec
    for part in path:
        if not isinstance(current, Mapping):
            return None
        current = current.get(part)
    return current if isinstance(current, str) else None


def validate_spec(
    spec: Mapping[str, Any],
    *,
    schema_path: Path | None = None,
) -> SpecValidation:
    """Validate a spec and return a detached, canonical copy on success."""

    if not _looks_like_mapping(spec):
        return SpecValidation(
            ok=False,
            spec=None,
            sha256=None,
            vi_name=None,
            target=None,
            diagnostics=("SPEC_NOT_OBJECT: the VI spec must be a JSON object",),
            node_keys=(),
            unverified_native_nodes=(),
        )

    try:
        encoded = canonical_json_bytes(dict(spec))
    except (TypeError, ValueError) as exc:
        return SpecValidation(
            ok=False,
            spec=None,
            sha256=None,
            vi_name=None,
            target=None,
            diagnostics=(f"SPEC_NOT_CANONICAL: {truncate(str(exc), 200)}",),
            node_keys=(),
            unverified_native_nodes=(),
        )

    digest = sha256_hex(encoded)
    if len(encoded) > MAX_SPEC_BYTES:
        return SpecValidation(
            ok=False,
            spec=None,
            sha256=digest,
            vi_name=_safe_str(spec, "vi", "name"),
            target=_safe_str(spec, "vi", "target"),
            diagnostics=(
                f"SPEC_TOO_LARGE: {len(encoded)} bytes exceeds the "
                f"{MAX_SPEC_BYTES}-byte limit",
            ),
            node_keys=(),
            unverified_native_nodes=(),
        )

    try:
        detached = json.loads(encoded.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return SpecValidation(
            ok=False,
            spec=None,
            sha256=digest,
            vi_name=None,
            target=None,
            diagnostics=(f"SPEC_NOT_CANONICAL: {truncate(str(exc), 200)}",),
            node_keys=(),
            unverified_native_nodes=(),
        )

    validator, schema_info = _load_validator(
        schema_path if schema_path is not None else default_schema_path()
    )
    if validator is None:
        return SpecValidation(
            ok=False,
            spec=None,
            sha256=digest,
            vi_name=_safe_str(spec, "vi", "name"),
            target=_safe_str(spec, "vi", "target"),
            diagnostics=schema_info,
            node_keys=(),
            unverified_native_nodes=(),
        )

    schema_errors = sorted(
        validator.iter_errors(detached),
        key=lambda error: (tuple(str(part) for part in error.absolute_path), error.message),
    )
    if schema_errors:
        diagnostics = tuple(
            f"SCHEMA: {_json_path(error.absolute_path)}: {truncate(error.message, 300)}"
            for error in schema_errors[:MAX_SCHEMA_ERRORS]
        )
        if len(schema_errors) > MAX_SCHEMA_ERRORS:
            diagnostics += (
                f"SCHEMA: {len(schema_errors) - MAX_SCHEMA_ERRORS} additional errors omitted",
            )
        return SpecValidation(
            ok=False,
            spec=None,
            sha256=digest,
            vi_name=_safe_str(detached, "vi", "name"),
            target=_safe_str(detached, "vi", "target"),
            diagnostics=diagnostics,
            node_keys=(),
            unverified_native_nodes=(),
        )

    diagnostics, node_keys, unverified = _semantic_errors(detached)
    if diagnostics:
        return SpecValidation(
            ok=False,
            spec=None,
            sha256=digest,
            vi_name=_safe_str(detached, "vi", "name"),
            target=_safe_str(detached, "vi", "target"),
            diagnostics=tuple(diagnostics),
            node_keys=tuple(node_keys),
            unverified_native_nodes=tuple(unverified),
        )

    return SpecValidation(
        ok=True,
        spec=detached,
        sha256=digest,
        vi_name=_safe_str(detached, "vi", "name"),
        target=_safe_str(detached, "vi", "target"),
        diagnostics=(),
        node_keys=tuple(node_keys),
        unverified_native_nodes=tuple(unverified),
    )


def _json_path(path_parts: Any) -> str:
    parts = list(path_parts)
    if not parts:
        return "$"
    rendered = "$"
    for part in parts:
        rendered += f"[{part}]" if isinstance(part, int) else f".{part}"
    return rendered


def _semantic_errors(
    spec: dict[str, Any],
) -> tuple[list[str], list[str], list[str]]:
    errors: list[str] = []
    controls = spec["controls"]
    indicators = spec["indicators"]
    nodes = spec["nodes"]
    connections = spec["connections"]
    target = spec["vi"]["target"]

    all_ids: dict[str, str] = {}
    for kind, entries in (("control", controls), ("indicator", indicators), ("node", nodes)):
        for entry in entries:
            entry_id = entry["id"]
            if entry_id in all_ids:
                errors.append(
                    f"DUPLICATE_ID: '{entry_id}' is used by more than one {kind}/terminal"
                )
            else:
                all_ids[entry_id] = kind

    labels: dict[str, str] = {}
    for terminal in list(controls) + list(indicators):
        label = terminal["name"].casefold()
        if label in labels:
            errors.append(
                f"DUPLICATE_LABEL: '{terminal['name']}' is declared more than once"
            )
        else:
            labels[label] = terminal["id"]

    node_specs: dict[str, Any] = {}
    node_keys: list[str] = []
    unverified_native_nodes: list[str] = []
    for node in nodes:
        node_id = node["id"]
        key = node["key"]
        if key not in node_keys:
            node_keys.append(key)
        node_spec = get_node(key)
        if node_spec is None:
            errors.append(
                f"UNKNOWN_NODE: node '{node_id}' uses key '{key}' which is not in "
                f"the trusted registry {REGISTRY_REVISION}"
            )
            continue
        node_specs[node_id] = node_spec
        if target not in node_spec.targets:
            errors.append(
                f"NODE_TARGET_MISMATCH: node '{node_id}' ({key}) does not support "
                f"target '{target}'"
            )
        if not node_spec.native_verified and node_id not in unverified_native_nodes:
            unverified_native_nodes.append(node_id)
        if node.get("parameters"):
            errors.append(
                f"UNSUPPORTED_NODE_PARAMETERS: node '{node_id}' ({key}) declares "
                "parameters that the registry has not verified"
            )

    terminals: dict[str, tuple[str, str]] = {}
    for terminal in controls:
        terminals[terminal["id"]] = ("out", terminal["data_type"])
    for terminal in indicators:
        terminals[terminal["id"]] = ("in", terminal["data_type"])

    incoming_drivers: dict[str, list[str]] = {}
    connected_from: set[str] = set()
    connected_to: set[str] = set()
    seen_connections: set[tuple[str, str]] = set()
    node_edges: dict[str, set[str]] = {}

    for index, connection in enumerate(connections):
        source = connection["from"]
        sink = connection["to"]
        if (source, sink) in seen_connections:
            errors.append(f"DUPLICATE_CONNECTION: {source} -> {sink} is repeated")
        seen_connections.add((source, sink))

        source_info = _resolve_endpoint(source, terminals, node_specs)
        sink_info = _resolve_endpoint(sink, terminals, node_specs)
        if source_info is None:
            problem = _missing_endpoint_problem(
                source, terminals, node_specs, all_ids
            )
            if problem:
                errors.append(f"{problem}: cannot resolve source endpoint '{source}'")
        if sink_info is None:
            problem = _missing_endpoint_problem(sink, terminals, node_specs, all_ids)
            if problem:
                errors.append(f"{problem}: cannot resolve sink endpoint '{sink}'")
        if source_info is None or sink_info is None:
            continue

        if source_info["direction"] != "out":
            errors.append(
                f"WRONG_DIRECTION: connection {index} source '{source}' is not an output"
            )
        if sink_info["direction"] != "in":
            errors.append(
                f"WRONG_DIRECTION: connection {index} sink '{sink}' is not an input"
            )
        if source_info["data_type"] != sink_info["data_type"]:
            errors.append(
                f"TYPE_MISMATCH: {source} ({source_info['data_type']}) cannot drive "
                f"{sink} ({sink_info['data_type']})"
            )
        incoming_drivers.setdefault(sink, []).append(source)
        connected_from.add(source)
        connected_to.add(sink)

        source_id, source_port = source.split(".", 1)
        sink_id, sink_port = sink.split(".", 1)
        if source_id in node_specs and sink_id in node_specs:
            node_edges.setdefault(source_id, set()).add(sink_id)

    for endpoint, sources in incoming_drivers.items():
        if len(sources) > 1:
            errors.append(
                f"MULTIPLE_DRIVERS: input '{endpoint}' is driven by "
                f"{len(sources)} connections ({', '.join(sources)})"
            )

    for terminal in controls:
        endpoint = f"{terminal['id']}.value"
        if endpoint not in connected_from:
            errors.append(f"UNCONNECTED_TERMINAL: control '{terminal['id']}' is not wired")
    for terminal in indicators:
        endpoint = f"{terminal['id']}.value"
        if endpoint not in connected_to:
            errors.append(
                f"UNCONNECTED_TERMINAL: indicator '{terminal['id']}' is not driven"
            )

    for node_id, node_spec in node_specs.items():
        for port in node_spec.ports:
            endpoint = f"{node_id}.{port.name}"
            if not port.required:
                continue
            if port.direction == "in" and endpoint not in connected_to:
                errors.append(
                    f"UNCONNECTED_PORT: required input '{endpoint}' has no driver"
                )
            if port.direction == "out" and endpoint not in connected_from:
                errors.append(
                    f"UNCONNECTED_PORT: required output '{endpoint}' is not wired"
                )

    cycle = _find_cycle(node_specs, node_edges)
    if cycle:
        errors.append(f"CYCLE_DETECTED: dataflow cycle {' -> '.join(cycle)}")

    return errors, node_keys, unverified_native_nodes


def _missing_endpoint_problem(
    endpoint: str,
    terminals: Mapping[str, tuple[str, str]],
    node_specs: Mapping[str, Any],
    all_ids: Mapping[str, str],
) -> str | None:
    if not isinstance(endpoint, str) or endpoint.count(".") != 1:
        return "UNKNOWN_ENDPOINT"
    entity_id = endpoint.split(".", 1)[0]
    if entity_id in terminals or entity_id in node_specs:
        return "UNKNOWN_PORT"
    if entity_id in all_ids:
        # An unknown registry node is already reported as UNKNOWN_NODE.
        return None
    return "UNKNOWN_ENDPOINT"


def _resolve_endpoint(
    endpoint: str,
    terminals: Mapping[str, tuple[str, str]],
    node_specs: Mapping[str, Any],
) -> dict[str, str] | None:
    if not isinstance(endpoint, str) or endpoint.count(".") != 1:
        return None
    entity_id, port_name = endpoint.split(".", 1)
    if entity_id in terminals:
        if port_name != "value":
            return None
        direction, data_type = terminals[entity_id]
        return {
            "kind": "terminal",
            "id": entity_id,
            "port": port_name,
            "direction": direction,
            "data_type": data_type,
        }
    node_spec = node_specs.get(entity_id)
    if node_spec is None:
        return None
    port = node_spec.port(port_name)
    if port is None:
        return None
    return {
        "kind": "node",
        "id": entity_id,
        "port": port_name,
        "direction": port.direction,
        "data_type": port.data_type,
    }


def _find_cycle(
    node_specs: Mapping[str, Any],
    edges: Mapping[str, set[str]],
) -> list[str] | None:
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def visit(node_id: str) -> list[str] | None:
        if node_id in visited:
            return None
        if node_id in visiting:
            try:
                start = stack.index(node_id)
            except ValueError:
                start = 0
            return [*stack[start:], node_id]
        visiting.add(node_id)
        stack.append(node_id)
        for neighbour in sorted(edges.get(node_id, ())):
            if neighbour in node_specs:
                found = visit(neighbour)
                if found:
                    return found
        stack.pop()
        visiting.remove(node_id)
        visited.add(node_id)
        return None

    for node_id in node_specs:
        found = visit(node_id)
        if found:
            return found
    return None


def target_support(target: str) -> tuple[bool, str]:
    """Return bridge-level target support, independent of schema validity."""

    if target not in SUPPORTED_TARGETS:
        return False, (
            f"TARGET_INVALID: '{target}' is not one of {sorted(SUPPORTED_TARGETS)}"
        )
    if target not in BUILDER_SUPPORTED_TARGETS:
        return False, (
            f"TARGET_NOT_SUPPORTED: target '{target}' has no verified builder in "
            f"registry {REGISTRY_REVISION}; only host is enabled and even host "
            "native generation is blocked until the Windows M0 proof"
        )
    return True, ""


def registry_snapshot() -> dict[str, Any]:
    return {
        "revision": REGISTRY_REVISION,
        "nodes": {
            key: {
                "kind": node.kind,
                "targets": list(node.targets),
                "status": node.status,
                "native_verified": node.native_verified,
                "ports": [
                    {
                        "name": port.name,
                        "direction": port.direction,
                        "type": port.data_type,
                        "required": port.required,
                    }
                    for port in node.ports
                ],
            }
            for key, node in sorted(NODE_REGISTRY.items())
        },
    }
