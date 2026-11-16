"""Developer diagnostics for a shared Linux/Windows codebase, not a LabVIEW probe."""
from __future__ import annotations

import importlib.util
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    print("=== LabVIEW AI Copilot 2019 — developer doctor ===")
    print("Repository:", ROOT)
    print("Working directory:", os.getcwd())
    print("OS:", platform.platform())
    print("Python:", sys.version.split()[0])
    print("Python executable:", sys.executable)
    print("Virtual environment:", sys.prefix != sys.base_prefix)
    print("Native LabVIEW 2019 generation: Windows and verified NI installation required")
    print("Native VI builder verified: NOT CHECKED (M0 evidence required)")
    print("Ollama: Optional; no network probe performed")
    print(
        "Original requested path exists:",
        Path("/home/aksm/Projects/lab_view_Ai_2019-main1/lab_view_Ai_2019-main").exists(),
    )

    try:
        proc = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        is_clone = proc.returncode == 0 and proc.stdout.strip() == "true"
    except (OSError, subprocess.TimeoutExpired):
        is_clone = False
    print("Git clone:", is_clone)
    if not is_clone:
        print("WARNING: Possibly a ZIP extraction; use a real Git clone for agent worktrees.")

    for package in ("pydantic", "jsonschema", "httpx", "PySide6", "pytest", "ruff"):
        print("Dependency", package + ":", bool(importlib.util.find_spec(package)))

    example = ROOT / "examples" / "add-two-numbers.v1.json"
    schema = ROOT / "schemas" / "vi-spec.v1.schema.json"
    if not example.is_file() or not schema.is_file():
        print("ERROR: Missing canonical example or VI schema")
        return 1

    try:
        data = json.loads(example.read_text(encoding="utf-8"))
        contract = json.loads(schema.read_text(encoding="utf-8"))
        assert data["schema_version"] == "1.0.0"
        assert contract["type"] == "object"
    except (ValueError, KeyError, AssertionError) as exc:
        print("ERROR: Invalid canonical JSON fixture:", exc)
        return 1

    if importlib.util.find_spec("jsonschema"):
        import jsonschema

        jsonschema.Draft202012Validator.check_schema(contract)
        jsonschema.validate(data, contract)
        print("Canonical JSON Schema: PASS")
    else:
        print("Canonical JSON Schema: SKIPPED (dependency not installed)")

    supported = (3, 11) <= sys.version_info[:2] < (3, 15)
    print("Supported Python version:", supported)
    if not supported:
        print("ERROR: Use Python 3.11–3.14; preferably 3.12")
        return 1
    if platform.system() == "Windows":
        print("REMINDER: Check LabVIEW 2019 32-bit for myRIO Toolkit and VI Scripting.")
    else:
        print("REMINDER: Linux runs planner/UI/mock only; actual LabVIEW build on Windows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
