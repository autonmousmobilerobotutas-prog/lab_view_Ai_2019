"""Bounded JSON/schema and logical graph validation. No native validation."""
import json
import math
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from labview_ai.resources import load_json

from .registry import REGISTRY, Port

ROOT = Path(__file__).resolve().parents[3]
MAX_BYTES = 262144


class SpecError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f'{code}: {message}')


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise SpecError('MALFORMED_JSON', 'Remove duplicate object keys.')
        result[key] = value
    return result


def _constant(value):
    raise SpecError('MALFORMED_JSON', 'Use finite JSON numbers.')


def _float(value):
    number = float(value)
    if not math.isfinite(number):
        raise SpecError('MALFORMED_JSON', 'Use finite JSON numbers.')
    return number


def _finite(value):
    try:
        return type(value) in (float, int) and math.isfinite(value)
    except OverflowError:
        return False


def strict_json(raw: str) -> Any:
    try:
        if len(raw.encode('utf-8')) > MAX_BYTES:
            raise SpecError('RESOURCE_LIMIT', 'Limit JSON to 256 KiB.')
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant, parse_float=_float)
    except (ValueError, RecursionError, UnicodeError) as exc:
        if isinstance(exc, SpecError):
            raise
        raise SpecError('MALFORMED_JSON', 'Supply one complete, strict JSON object.') from exc


def load_schema() -> dict:
    """Read the frozen repository schema; never resolve remote references."""
    try:
        return load_json('vi-spec.v1.schema.json')
    except (OSError, ValueError) as exc:
        raise SpecError('SCHEMA_UNAVAILABLE', 'Install the repository schema alongside src.') from exc


def validate_spec(value: str | dict) -> dict:
    """Return a detached valid logical spec, or a stable coded diagnostic."""
    if not isinstance(value, str):
        try:
            value = json.dumps(value, allow_nan=False)
        except (ValueError, TypeError, RecursionError) as exc:
            raise SpecError('MALFORMED_JSON', 'Supply JSON-compatible finite values.') from exc
    spec = strict_json(value)
    errors = list(Draft202012Validator(load_schema()).iter_errors(spec))
    if errors:
        error = errors[0]
        path = '/'.join(map(str, error.absolute_path)) or '$'
        code = 'RESOURCE_LIMIT' if error.validator in ('maxItems', 'maxLength') else 'SCHEMA_INVALID'
        raise SpecError(code, f'Correct {path} to satisfy {error.validator}.')
    if spec['vi']['target'] != 'host':
        raise SpecError('TARGET_UNSUPPORTED', 'Only host logical planning is supported.')
    ports = {}
    ids = set()
    node_ids = {node['id'] for node in spec['nodes']}
    for group in ('controls', 'indicators', 'nodes'):
        for item in spec[group]:
            ident = item['id']
            if ident in ids:
                raise SpecError('DUPLICATE_ID', f'Give {ident} a globally unique ID.')
            ids.add(ident)
            if group == 'nodes':
                node = REGISTRY.get(item['key'])
                if node is None:
                    raise SpecError('UNKNOWN_NODE', 'Use a registered logical node key.')
                if item.get('parameters'):
                    raise SpecError('UNSUPPORTED_PARAMETERS', 'numeric.add accepts no parameters.')
                definitions = node.ports
            else:
                if 'default' in item:
                    default, dtype = item['default'], item['data_type']
                    valid = {
                        'DBL': _finite(default),
                        'I32': type(default) is int and -(2**31) <= default < 2**31,
                        'U32': type(default) is int and 0 <= default < 2**32,
                        'Boolean': type(default) is bool,
                        'String': type(default) is str,
                    }[dtype]
                    if not valid:
                        raise SpecError('DEFAULT_TYPE', f'Use a {dtype} default for {ident}.')
                definitions = (('value', Port(
                    'out' if group == 'controls' else 'in', item['data_type'])),)
            ports.update({f'{ident}.{name}': port for name, port in definitions})
    used = set()
    driven = set()
    graph = {ident: set() for ident in node_ids}
    for wire in spec['connections']:
        source, sink = wire['from'], wire['to']
        for endpoint in (source, sink):
            if endpoint.split('.')[0] not in ids:
                raise SpecError('UNKNOWN_ENDPOINT', f'Define the object referenced by {endpoint}.')
            if endpoint not in ports:
                raise SpecError('UNKNOWN_PORT', f'Use a defined port instead of {endpoint}.')
        if ports[source].direction != 'out' or ports[sink].direction != 'in':
            raise SpecError('PORT_DIRECTION', 'Wire an output to an input.')
        if ports[source].data_type != ports[sink].data_type:
            raise SpecError('TYPE_MISMATCH', 'Wire matching types; coercions are unverified.')
        if sink in driven:
            raise SpecError('MULTIPLE_DRIVERS', f'Connect only one driver to {sink}.')
        driven.add(sink)
        used.update((source, sink))
        start, end = source.split('.')[0], sink.split('.')[0]
        if start in node_ids and end in node_ids:
            graph[start].add(end)
    visiting, visited = set(), set()

    def visit(node):
        if node in visiting:
            raise SpecError('CYCLE', 'Remove feedback; cycles are unsupported.')
        if node in visited:
            return
        visiting.add(node)
        for child in graph[node]:
            visit(child)
        visiting.remove(node)
        visited.add(node)

    for node in graph:
        visit(node)
    for endpoint, port in ports.items():
        if port.required and endpoint not in used:
            raise SpecError('REQUIRED_PORT', f'Connect required terminal {endpoint}.')
    return spec
