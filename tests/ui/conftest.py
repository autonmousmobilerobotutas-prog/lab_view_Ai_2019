"""Shared pytest configuration for the Qt UI suite.

Forces the offscreen platform by default so tests run headlessly on Omarchy and
in CI. Override by exporting ``QT_QPA_PLATFORM`` yourself before running pytest.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from fakes import FakeBuilder, FakePlanner, FakeProbe  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    """One QApplication for the whole session (Qt forbids multiple instances)."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app
    app.processEvents()


@pytest.fixture
def make_window(qapp):
    """Factory that builds a MainWindow around fake ports and cleans it up."""
    from labview_ai.ui.main_window import MainWindow

    created: list[MainWindow] = []

    def _make(
        planner=None,
        builder=None,
        probe=None,
        *,
        probe_on_start: bool = False,
        **kwargs,
    ) -> MainWindow:
        window = MainWindow(
            planner if planner is not None else FakePlanner(),
            builder if builder is not None else FakeBuilder(),
            planner_source=kwargs.pop("planner_source", "fake planner (test)"),
            builder_source=kwargs.pop("builder_source", "fake builder (test)"),
            health_probe=probe if probe is not None else FakeProbe(),
            probe_on_start=probe_on_start,
            **kwargs,
        )
        window.show()
        created.append(window)
        return window

    yield _make

    for window in created:
        window.shutdown(timeout_ms=3000)
        window.close()
        window.deleteLater()
    qapp.processEvents()
