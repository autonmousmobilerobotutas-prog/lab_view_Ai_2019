"""Experimental PyInstaller entry point for the desktop companion.

Not executed or verified in this repository — see packaging/README.md.
Run from the repository root:

    pyinstaller --noconfirm --console --collect-all PySide6 packaging/pyinstaller/entry.py
"""
from __future__ import annotations

from labview_ai.ui.app import run

if __name__ == "__main__":
    raise SystemExit(run())
