"""Windowed executable entry; errors never expose private transcript content."""
from __future__ import annotations

import os
import sys

from labview_ai.ui.app import run

if __name__ == '__main__':
    # Windowed Windows executables have no stdout/stderr. Keep third-party writes safe.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    if sys.stderr is None:
        sys.stderr = open(os.devnull, 'w', encoding='utf-8')
    raise SystemExit(run())
