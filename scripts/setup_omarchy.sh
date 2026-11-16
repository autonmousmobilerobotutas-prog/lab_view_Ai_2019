#!/usr/bin/env bash
# Portable Omarchy / Arch bootstrap. Does not modify the system Python.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
echo "Repository: $ROOT"

VENV_PY="$ROOT/.venv/bin/python"

supported_python() {
  "$1" -c 'import sys; raise SystemExit(0 if (3, 11) <= sys.version_info[:2] < (3, 15) else 1)' >/dev/null 2>&1
}

if [[ -x "$VENV_PY" ]]; then
  if ! supported_python "$VENV_PY"; then
    echo "ERROR: Existing .venv uses unsupported Python (requires 3.11–3.14)." >&2
    echo "Rename only .venv, then rerun this script; do not delete the repository." >&2
    exit 1
  fi
  echo "Reusing supported virtual environment: $VENV_PY"
elif command -v uv >/dev/null 2>&1; then
  echo "Creating .venv using uv-managed Python 3.12..."
  echo "If Python 3.12 is missing, uv may download it during this setup."
  uv venv --python 3.12 "$ROOT/.venv"
else
  PYTHON_BIN=""
  for candidate in python3.12 python3.11 python3.13 python3.14 python3; do
    if command -v "$candidate" >/dev/null 2>&1 && supported_python "$candidate"; then
      PYTHON_BIN="$candidate"
      break
    fi
  done
  if [[ -z "$PYTHON_BIN" ]]; then
    echo "ERROR: No compatible Python 3.11–3.14 interpreter found." >&2
    echo "On Omarchy: install uv, run 'uv python install 3.12', and rerun." >&2
    echo "Do not replace or downgrade your system Python 3.15." >&2
    exit 1
  fi
  echo "Creating .venv with $PYTHON_BIN"
  "$PYTHON_BIN" -m venv "$ROOT/.venv"
fi

if [[ ! -x "$VENV_PY" ]] || ! supported_python "$VENV_PY"; then
  echo "ERROR: Could not create a supported Python virtual environment." >&2
  exit 1
fi
"$VENV_PY" --version

if command -v uv >/dev/null 2>&1; then
  echo "Installing editable project and development/UI dependencies using uv..."
  uv pip install --python "$VENV_PY" -e ".[dev,ui]"
else
  echo "Installing editable project and development/UI dependencies using pip..."
  "$VENV_PY" -m pip install -e ".[dev,ui]"
fi

"$VENV_PY" scripts/doctor.py
echo "Setup complete. Activate only if desired: source .venv/bin/activate"
echo "Test: .venv/bin/python -m pytest -q"
echo "UI (once its branch is checked out): .venv/bin/python -m labview_ai.ui --skip-probe"
echo "NOTE: Native LabVIEW 2019 generation is unavailable on Linux."
