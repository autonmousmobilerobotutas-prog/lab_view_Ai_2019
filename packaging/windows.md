# Windows packaging — companion app first, native VI build only after M0 evidence

Windows is the **only** platform where native LabVIEW 2019 VI generation can
ever run — and it is **not available yet**. Two separate layers:

1. **The Python companion app** (this repository): installs and runs on Windows
   today in planning + `MOCK_ONLY` mode, exactly like Linux.
2. **Native `.vi` generation**: requires LabVIEW 2019 installed *and licensed by
   you*, plus Agent B's demonstrated builder (M0 evidence). Until that evidence
   exists, the app shows `Native VI build: UNVERIFIED` and returns `MOCK_ONLY`.

Nothing in this repository installs, patches or redistributes NI software.

## Layer 1 — run the companion app on Windows

### Prerequisites (user-supplied)

- Windows 10/11 with a supported Python: 3.11–3.14 (3.12 preferred), 64-bit is
  fine — the Python↔LabVIEW bridge is file-based (see
  `docs/INTEGRATION_PROTOCOL.md`), not an in-process COM dependency.
- Git, and a private working directory (not a synced/cloud folder as the live
  workspace).

### Setup (PowerShell, repository root)

~~~powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[ui,dev]"
python -m ruff check .
python -m pytest -q
python -m labview_ai.ui --smoke      # headless proof line, exit code 0
python -m labview_ai.ui              # interactive window
~~~

`--smoke` performs no network I/O; without `--skip-probe` the app may check
loopback Ollama at `127.0.0.1:11434` only.

### Expected honest status on a fresh Windows install

| Field | Value |
| --- | --- |
| Planner | `offline template demo … (NOT AI)` until Agent A's `create_planner()` exists |
| Builder | `offline mock demo (MOCK_ONLY, creates no .vi)` until Agent B's `create_builder()` exists |
| Native VI build | `UNVERIFIED` — M0 evidence required |
| Any build request | `MOCK_ONLY`, artifacts: `none — no files were produced` |

## Layer 2 — real NI/LabVIEW prerequisites (installed separately, never shipped)

Checked in this order before any native claim is made:

- [ ] LabVIEW **2019** installed and licensed on this machine (the myRIO
      Toolkit for LabVIEW 2019 requires the **32-bit** LabVIEW — verify which
      bitness your toolkit needs; do not mix bitnesses).
- [ ] VI Scripting enabled and a successful manual scripting probe (Agent B's
      M0 checklist: `docs/agents/PROMPT_AGENT_B_LABVIEW_BRIDGE.md` /
      task B06–B07).
- [ ] myRIO Toolkit / Studica dependencies installed **by you**, from their
      official sources, only if your project needs them.
- [ ] Agent B's `labview_ai.bridge.create_builder()` exists and passes its
      tests; only then does `load_ports()` pick it up automatically.
- [ ] Workspace directory created by the app under your chosen private folder
      (never Google Drive as the live build directory — see
      `docs/ARCHITECTURE.md`).

If any item is missing, the UI keeps showing `UNVERIFIED` / `MOCK_ONLY`. It
never substitutes pseudocode or a mock for a real VI.

## Packaging the Windows app (experimental — not executed in this repository)

~~~powershell
python -m pip install pyinstaller      # local only; not a project dependency
pyinstaller --noconfirm --console --collect-all PySide6 packaging/pyinstaller/entry.py
~~~

Post-build verification checklist:

- [ ] `dist\labview-ai-copilot\` starts on a machine **without** the repo.
- [ ] Status bar still reads `MOCK_ONLY` / `UNVERIFIED` (no false native claims).
- [ ] No NI DLLs, no LabVIEW files, no `.vi`, no model weights, no credentials
      are inside the bundle (`dir /s *.vi` must return nothing).
- [ ] PySide6/Qt LGPL notices and relinking materials are included.
- [ ] The exe makes no external network connections (loopback Ollama only).

**Status: experimental, not run, not verified.** Treat any binary produced this
way as untested until the checklist is completed and recorded.

## Safety notes for Windows users

- Build-only: generated code is never auto-deployed to motors or hardware.
- Cancellation in the UI is a software request, **not** an emergency stop.
- Keep original project VIs immutable; the app writes only inside its own
  workspace (job protocol in `docs/INTEGRATION_PROTOCOL.md`).
