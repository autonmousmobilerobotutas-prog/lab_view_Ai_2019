"""Logical ports only; this registry grants no native execution authority."""
from dataclasses import dataclass
from types import MappingProxyType

REVISION = 'logical-registry-v1'


@dataclass(frozen=True)
class Port:
    direction: str
    data_type: str
    required: bool = True


@dataclass(frozen=True)
class Node:
    key: str
    targets: tuple[str, ...]
    ports: tuple[tuple[str, Port], ...]
    provenance: tuple[str, ...]
    native_mapping: str = 'UNVERIFIED'


REGISTRY = MappingProxyType({'numeric.add': Node(
    'numeric.add', ('host',),
    (('x', Port('in', 'DBL')), ('y', Port('in', 'DBL')), ('result', Port('out', 'DBL'))),
    ('docs/VI_SPECIFICATION.md',),
)})
