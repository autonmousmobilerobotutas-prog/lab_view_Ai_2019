"""Trusted local node registry for the bridge MVP.

A spec may only reference keys listed here.  These entries are *logical*
mappings: they describe the intended ports for validation and mock planning.
They deliberately do **not** contain LabVIEW VI Scripting class names, because
no such name may be written down before the Windows LabVIEW 2019 M0 probe has
recorded it.  Native verification remains false.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, Mapping

DataType = Literal["DBL", "I32", "U32", "Boolean", "String"]
PortDirection = Literal["in", "out"]

REGISTRY_REVISION = "local-registry-v1"
SUPPORTED_TARGETS = frozenset({"host", "myrio_rt"})
BUILDER_SUPPORTED_TARGETS = frozenset({"host"})


@dataclass(frozen=True, slots=True)
class PortSpec:
    name: str
    direction: PortDirection
    data_type: DataType
    required: bool = True


@dataclass(frozen=True, slots=True)
class NodeSpec:
    key: str
    kind: str
    targets: tuple[str, ...]
    ports: tuple[PortSpec, ...]
    status: str
    native_verified: bool
    note: str

    def port(self, name: str) -> PortSpec | None:
        for candidate in self.ports:
            if candidate.name == name:
                return candidate
        return None


NODE_REGISTRY: Mapping[str, NodeSpec] = MappingProxyType(
    {
        "numeric.add": NodeSpec(
            key="numeric.add",
            kind="primitive",
            targets=("host",),
            ports=(
                PortSpec("x", "in", "DBL"),
                PortSpec("y", "in", "DBL"),
                PortSpec("result", "out", "DBL"),
            ),
            status="candidate-unverified",
            native_verified=False,
            note=(
                "Logical numeric Add mapping only. The actual LabVIEW 2019 node and "
                "terminal references must be recorded by the M0 BuilderProbe before "
                "native generation is enabled."
            ),
        ),
        "boolean.and": NodeSpec(
            key="boolean.and",
            kind="primitive",
            targets=("host",),
            ports=(
                PortSpec("x", "in", "Boolean"),
                PortSpec("y", "in", "Boolean"),
                PortSpec("result", "out", "Boolean"),
            ),
            status="candidate-unverified",
            native_verified=False,
            note=(
                "Logical Boolean AND mapping only. Native verification is pending "
                "the Windows LabVIEW 2019 M0 proof."
            ),
        ),
    }
)


def get_node(key: str) -> NodeSpec | None:
    return NODE_REGISTRY.get(key)


def node_keys() -> tuple[str, ...]:
    return tuple(sorted(NODE_REGISTRY))
