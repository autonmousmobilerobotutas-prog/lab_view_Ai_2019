"""Static guard: the UI package must stay cross-platform and process-free.

These checks encode two hard rules:

1. The desktop UI never imports Windows-only / NI / COM libraries, so it starts
   on Omarchy without LabVIEW installed.
2. The UI never spawns processes or shells out — prompts, model output and
   retrieved documents are untrusted and must not reach an executor.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UI_PACKAGE = ROOT / "src" / "labview_ai" / "ui"

FORBIDDEN_TOKENS: tuple[str, ...] = (
    "win32com",
    "pythoncom",
    "win32api",
    "comtypes",
    "pywinauto",
    "windll",
    "winreg",
    "subprocess",
    "os.system",
    "popen",
    "lvbas",
    "ActiveX",
)


def _ui_sources() -> list[Path]:
    return sorted(UI_PACKAGE.rglob("*.py"))


def test_ui_package_files_exist() -> None:
    files = _ui_sources()
    assert files, "UI package not found"
    assert any(path.name == "main_window.py" for path in files)


def test_no_windows_only_or_process_tokens_in_ui_sources() -> None:
    violations: list[str] = []
    for path in _ui_sources():
        text = path.read_text("utf-8")
        for token in FORBIDDEN_TOKENS:
            if token.lower() in text.lower():
                violations.append(f"{path.relative_to(ROOT)}: {token}")
    assert violations == [], f"Forbidden tokens in UI package: {violations}"


def test_ui_modules_do_not_import_ni_or_windows_modules() -> None:
    before = set(sys.modules)
    import labview_ai.ui.app  # noqa: F401
    import labview_ai.ui.main_window  # noqa: F401
    import labview_ai.ui.ports  # noqa: F401

    leaked = [
        name
        for name in set(sys.modules) - before
        if re.match(r"^(win32\w*|pythoncom|comtypes|winreg)$", name)
    ]
    assert leaked == [], f"Windows-only modules loaded by the UI: {leaked}"


def test_ui_import_does_not_require_labview_or_bridge() -> None:
    """Importing the UI must succeed with only the shared contracts present."""
    import importlib

    module = importlib.import_module("labview_ai.ui.main_window")
    assert hasattr(module, "MainWindow")
