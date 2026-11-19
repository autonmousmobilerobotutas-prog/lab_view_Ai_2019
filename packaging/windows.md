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

## Packaging the Windows app

~~~powershell
python -m pip install pyinstaller      # local only; not a project dependency
python scripts/build_windows.py
~~~

For an internal bundle with STEP conversion, use a 64-bit Windows Python
environment with the `cad` extra installed.

~~~powershell
python -m pip install -e ".[ui,cad]"
python scripts/build_windows.py --with-step
~~~

The default bundle supports local STL and triangulated OBJ. The STEP variant
also bundles the Open Cascade runtime. Both variants accept geometry selected
by the user and ship without private CAD or project files. Review the
third-party distribution terms for each bundled runtime before sharing.

To validate a copied bundle on Windows with an approved local CAD file:

~~~powershell
.\RobotEngineeringAssistant.exe --verify-workspace "C:\Temp\RobotVerify" --verify-cad "C:\Approved\part.step"
~~~

The verification mode uses temporary settings and history. It exercises
component lookup, the MD2 pinout, chat history, and CAD when supplied, and
writes screenshots and a result file to the specified folder.

### Versioned internal release candidate

Use a fresh Windows x64 environment. The requirements file locks the
tested Python package versions, including the build tool and the optional
STEP backend.

~~~powershell
uv venv .venv --python 3.12.16
uv pip sync --python .\.venv\Scripts\python.exe packaging/windows-release-requirements.txt
uv pip install --python .\.venv\Scripts\python.exe --no-deps --no-build-isolation -e .
uv pip check --python .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe scripts/build_windows.py --with-step --release-candidate
~~~

The candidate directory under `dist` contains a stamped EXE, the complete
portable folder, and a versioned ZIP. The bundle manifest contains SHA-256
file hashes, and wheel notices and first-run instructions are included.
This recreates the build environment and procedure. Byte-for-byte stability
of the frozen executable across different Windows installations has not
been established.

Fresh-profile verification uses `--verify-workspace` and `--verify-step`.
The latter requires the packaged converter to create and reopen a synthetic
STEP, alongside basic STL and OBJ tests. The PDF fixture verifies a page
citation, offline reopening, and original-page preview. These checks do not
sign in to Google. See [first-run instructions](FIRST_RUN.md) and the
[redistribution review](REDISTRIBUTION_REVIEW.md) for the promotion gate.

The script creates the one-folder release at
`dist\windows\RobotEngineeringAssistant\`. Keep the executable beside its
`_internal` directory. The build runs PyInstaller with a controlled `PATH` so
unrelated native DLLs installed by developer tools cannot leak into Qt's
dependency set. It also rejects the incompatible non-system `icuuc.dll` that
was found during the first release smoke test.

Post-build verification checklist:

- [x] The copied one-folder release starts outside the repository.
- [x] Status remains honest about offline planning and unverified native VI generation.
- [x] No NI DLLs, LabVIEW project files, `.vi` files, model weights or credentials
      are inside the bundle (`dir /s *.vi` must return nothing).
- [ ] PySide6/Qt LGPL notices and relinking materials are included.
- [x] Application code only probes loopback Ollama; the packaged `--smoke` path
      performs no network I/O.

**Milestone 1 status (2026-11-19): verified on the build workstation.** The
outside-repository `--smoke` run exited 0 and a normal packaged launch displayed
the full desktop workspace. Distribution remains internal until the Qt LGPL
notice/relinking-material checklist item is completed and a clean-machine test
is recorded.

## Safety notes for Windows users

- Build-only: generated code is never auto-deployed to motors or hardware.
- Cancellation in the UI is a software request, **not** an emergency stop.
- Keep original project VIs immutable; the app writes only inside its own
  workspace (job protocol in `docs/INTEGRATION_PROTOCOL.md`).
