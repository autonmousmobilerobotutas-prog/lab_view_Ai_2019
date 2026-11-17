"""PySide6 companion desktop UI for LabVIEW AI Copilot 2019.

Design rules for this package:

- Consume ``PlannerPort`` / ``BuilderPort`` only through dependency injection.
- Never import Windows-only, COM or NI libraries (startup must work on Linux).
- Render contract states truthfully: ``MOCK_ONLY`` is never described as a
  generated ``.vi`` (see :mod:`labview_ai.ui.states`).
"""
from __future__ import annotations

from typing import Any

__all__ = ["run"]


def run(argv: list[str] | None = None) -> int:
    """Launch the desktop app. Imported lazily so importing this package stays cheap."""
    from labview_ai.ui.app import run as _run

    return _run(argv)


def __getattr__(name: str) -> Any:  # pragma: no cover - convenience re-export
    if name == "MainWindow":
        from labview_ai.ui.main_window import MainWindow

        return MainWindow
    raise AttributeError(name)
