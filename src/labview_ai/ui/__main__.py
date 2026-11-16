"""Module entry point: ``python -m labview_ai.ui``."""
from __future__ import annotations

import sys

from labview_ai.ui.app import run

if __name__ == "__main__":
    sys.exit(run())
