#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
echo "Repository: $ROOT"

if command -v python3.12 >/dev/null 2>&1; then
  PYTHON_BIN=python3.12
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN=python3
else
  echo "ERROR: Python 3.11+ not found. Install an appropriate Python interpreter." >&2
  exit 1
fi

"$PYTHON_BIN" -c 'import sys; assert (3, 11) <= sys.version_info[:2] < (3, 15), "Python 3.11 through 3.14 required"'
echo "Using interpreter: $PYTHON_BIN"

if [ ! -f "$ROOT/.venv/bin/python" ]; then
  "$PYTHON_BIN" -m venv "$ROOT/.venv"
fi

"$ROOT/.venv/bin/python" -m pip install --upgrade pip
"$ROOT/.venv/bin/python" -m pip install -e ".[dev,ui]"
"$ROOT/.venv/bin/python" scripts/doctor.py
echo "Setup complete. Activate with: source .venv/bin/activate"
echo "Offline tests: .venv/bin/python -m pytest -q"
echo "NOTE: Native LabVIEW 2019 generation needs Windows and is not available on Omarchy."
