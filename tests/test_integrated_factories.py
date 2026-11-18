"""Real merged-package integration: core + bridge + UI ports, never native LabVIEW."""
from __future__ import annotations

from pathlib import Path

import platformdirs

from labview_ai.bridge import BridgeBuilder
from labview_ai.contracts import GenerationRequest
from labview_ai.core import OfflinePlanner
from labview_ai.ui.ports import load_ports


def test_ui_uses_core_and_bridge_instead_of_demo_fallbacks(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(platformdirs, "user_data_path", lambda *args, **kwargs: tmp_path)
    loaded = load_ports()

    assert isinstance(loaded.planner, OfflinePlanner)
    assert isinstance(loaded.builder, BridgeBuilder)
    assert loaded.builder.mock_only is True
    assert loaded.builder_source == "labview_ai.bridge.create_builder()"
    assert loaded.planner_source == "labview_ai.core.create_planner()"

    planned = loaded.planner.plan(GenerationRequest(prompt="add two numbers", target="host"))
    assert planned.status == "valid"
    assert planned.spec is not None

    denied = loaded.builder.build(planned.spec, approved=False)
    assert denied.state == "blocked"
    assert denied.artifacts == ()
    assert not (tmp_path / "jobs" / "requests").exists()
    assert not (tmp_path / "jobs" / "results").exists()

    approved = loaded.builder.build(planned.spec, approved=True)
    assert approved.state == "mock_only"
    assert approved.validation_level == "NONE"
    assert list(tmp_path.rglob("*.vi")) == []


def test_integrated_planner_rejects_myrio_until_verified(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(platformdirs, "user_data_path", lambda *args, **kwargs: tmp_path)
    loaded = load_ports()
    blocked = loaded.planner.plan(GenerationRequest(prompt="add two numbers", target="myrio_rt"))
    assert blocked.status == "blocked"
    assert blocked.spec is None
    assert "TARGET_UNSUPPORTED" in " ".join(blocked.diagnostics)


def test_instantiated_native_builder_is_still_unavailable(tmp_path: Path) -> None:
    native = BridgeBuilder(tmp_path, backend="native", platform_name="Linux")
    readiness = native.native_readiness()
    assert readiness.available is False
