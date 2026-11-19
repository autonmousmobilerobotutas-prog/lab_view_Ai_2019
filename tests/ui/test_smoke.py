"""Smoke tests: the window builds, renders and the CLI entry point starts."""
from __future__ import annotations

import os
import platform
import subprocess
import sys
from pathlib import Path

from labview_ai.ui.main_window import SAFETY_FOOTER
from labview_ai.ui.ports import load_ports
from labview_ai.ui.project_panel import ProjectPanel

ROOT = Path(__file__).resolve().parents[2]


def test_window_builds_three_panes_and_truthful_footer(make_window) -> None:
    window = make_window()
    assert window.isVisible()
    assert "LabVIEW AI Copilot 2019" in window.windowTitle()
    assert isinstance(window.project_panel, ProjectPanel)
    assert window.chat_panel.isVisible()
    assert window.inspector_tabs.indexOf(window.build_panel) == 1
    window.inspector_tabs.setCurrentWidget(window.build_panel)
    assert window.build_panel.isVisible()
    assert "Build-only" in SAFETY_FOOTER
    assert "no .vi file" in window.footer_label.text()


def test_injected_port_sources_are_visible(make_window) -> None:
    window = make_window()
    assert "fake planner (test)" in window.ports_label.text()
    assert "fake builder (test)" in window.ports_label.text()


def test_offline_mode_and_capability_labels(make_window) -> None:
    window = make_window()
    assert "LOCAL-ONLY" in window.mode_label.text()
    assert window.labview_label.text()  # native build capability always stated
    assert "Native VI build" in window.labview_label.text()


def test_cli_smoke_entry_starts_and_exits_zero() -> None:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    proc = subprocess.run(
        [sys.executable, "-m", "labview_ai.ui", "--smoke"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "SMOKE_OK" in proc.stdout
    assert "target=host" in proc.stdout
    assert f"capability={platform.system()}:False" in proc.stdout


def test_load_ports_returns_protocol_shaped_objects() -> None:
    loaded = load_ports()
    assert callable(getattr(loaded.planner, "plan", None))
    assert callable(getattr(loaded.builder, "build", None))
    assert isinstance(loaded.planner_source, str) and loaded.planner_source
    assert isinstance(loaded.builder_source, str) and loaded.builder_source
    assert loaded.notes
