"""Truthful MOCK_ONLY adapter.

The mock adapter never starts LabVIEW, never writes a ``.vi`` and never reports
``completed``.  Its only artifacts are explicitly labelled JSON reports that
state that no native build occurred.  This is what the Linux/Omarchy and UI
workflows consume until the Windows M0 proof exists.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Literal

from .adapter import AdapterResult, JobContext
from .manifests import BUILDER_REVISION
from .registry import REGISTRY_REVISION, get_node

MockSimulation = Literal["ok", "fail", "error"]


@dataclass(frozen=True, slots=True)
class MockOptions:
    delay_seconds: float = 0.0
    simulate: MockSimulation = "ok"
    notes: tuple[str, ...] = ()


class MockBuilderAdapter:
    name = "mock"
    produces_native_artifacts = False

    def __init__(self, options: MockOptions | None = None) -> None:
        self.options = options or MockOptions()

    def available(self) -> tuple[bool, tuple[str, ...]]:
        return True, ()

    def build(self, context: JobContext, *, timeout_seconds: float) -> AdapterResult:
        log = context.log
        log.event(
            "mock_build_started",
            job_id=context.job_id,
            timeout_seconds=timeout_seconds,
            simulate=self.options.simulate,
        )
        if self.options.delay_seconds > 0:
            time.sleep(self.options.delay_seconds)

        if self.options.simulate == "error":
            raise RuntimeError("simulated mock adapter crash with token=should-not-leak")

        if self.options.simulate == "fail":
            log.event("mock_build_simulated_failure", job_id=context.job_id)
            return AdapterResult(
                state="failed",
                validation_level="NONE",
                diagnostics=(
                    "MOCK_SIMULATED_FAILURE: the mock adapter was asked to fail; "
                    "no LabVIEW process was started and no .vi was created",
                    *self.options.notes,
                ),
                error_code="MOCK_SIMULATED_FAILURE",
                metadata={"native_builder_invoked": False},
            )

        report_relative = f"results/{context.job_id}/mock/mock_build_report.json"
        report = self._build_report(context)
        context.layout.write_json(report_relative, report, replace=True)
        log.event(
            "mock_build_finished",
            job_id=context.job_id,
            state="mock_only",
            artifact=report_relative,
        )
        diagnostics = [
            "MOCK_ONLY: no LabVIEW process was started and no .vi file was created.",
            "MOCK_ONLY: this job only validates packaging and reports a simulated plan.",
        ]
        if context.spec.get("nodes"):
            diagnostics.append(
                "MOCK_ONLY: node mappings are logical candidates; native verification "
                "is pending the Windows LabVIEW 2019 M0 proof."
            )
        diagnostics.extend(self.options.notes)
        return AdapterResult(
            state="mock_only",
            validation_level="NONE",
            artifacts=(report_relative,),
            diagnostics=tuple(diagnostics),
            error_code=None,
            metadata={"native_builder_invoked": False},
        )

    def _build_report(self, context: JobContext) -> dict[str, Any]:
        spec = context.spec
        planned_nodes: list[dict[str, Any]] = []
        for node in spec.get("nodes", []):
            key = node.get("key", "")
            node_spec = get_node(key) if isinstance(key, str) else None
            planned_nodes.append(
                {
                    "id": node.get("id"),
                    "key": key,
                    "registry_status": node_spec.status if node_spec else "untrusted",
                    "native_verified": bool(node_spec.native_verified) if node_spec else False,
                    "native_class_name": None,
                }
            )

        return {
            "protocol_version": "1.0",
            "report_kind": "mock_build_report",
            "mock_only": True,
            "executable_vi_produced": False,
            "native_builder_invoked": False,
            "job_id": context.job_id,
            "spec_sha256": context.spec_sha256,
            "vi": {
                "name": spec["vi"]["name"],
                "target": spec["vi"]["target"],
                "description": spec["vi"].get("description", ""),
            },
            "registry_revision": REGISTRY_REVISION,
            "builder_revision": BUILDER_REVISION,
            "validation": {
                "level": "NONE",
                "evidence": ["simulation only", "no native LabVIEW inspection"],
            },
            "front_panel": {
                "controls": spec.get("controls", []),
                "indicators": spec.get("indicators", []),
            },
            "planned_nodes": planned_nodes,
            "planned_connections": [
                {"from": connection["from"], "to": connection["to"]}
                for connection in spec.get("connections", [])
            ],
            "note": (
                "This JSON is a simulated job report. It is not a LabVIEW VI, "
                "does not contain VI binary data and cannot be opened in LabVIEW."
            ),
        }
