# LabVIEW AI Copilot 2019

**Status:** Cross-platform Python development; **native editable LabVIEW VI generation is not yet verified or implemented**.
**Repository:** https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019

Local-first companion for planning, reviewing and eventually building native LabVIEW 2019 VIs. The intended stack uses Python, PySide6, optional local Ollama, a validated JSON VI specification, and a reviewed LabVIEW 2019 VI Scripting builder. NI myRIO-1900 / Studica robotics support is a future separately verified milestone.

> Independent student project, not affiliated with NI, Nigel AI or Studica. Do not auto-run, deploy, energize motors or modify original VIs. An approved MOCK_ONLY JSON report is **not** a native LabVIEW .vi.

## Quick start — any new computer

A Git clone contains source and documents, **not** another computer's Python environment, model downloads, NI software or private project files. Use Python **3.11 through 3.14**, preferably **3.12**. Each clone or Git worktree needs its own local .venv.

### Omarchy / Arch Linux

Install Git and uv first if needed (uv may already be installed through mise or another version manager).

    sudo pacman -S --needed git uv
    uv python install 3.12
    git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git
    cd lab_view_Ai_2019
    bash scripts/setup_omarchy.sh
    .venv/bin/python scripts/doctor.py
    .venv/bin/python -m pytest -q
    .venv/bin/python -m ruff check .

On Omarchy, system Python 3.15 is not supported by this project. The updated setup script can use uv-managed Python 3.12 without replacing your system Python.

### Windows 10/11 (PowerShell)

Install Git and a supported Python (3.12 recommended) or uv. A private repository requires GitHub authentication.

    New-Item -ItemType Directory -Force -Path "$HOME\Projects" | Out-Null
    Set-Location "$HOME\Projects"
    git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git
    Set-Location .\lab_view_Ai_2019
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
    .\.venv\Scripts\python.exe scripts\doctor.py
    .\.venv\Scripts\python.exe -m pytest -q
    .\.venv\Scripts\python.exe -m ruff check .

Using -ExecutionPolicy Bypass above changes only that PowerShell invocation, not the machine-wide setting. **LabVIEW 2019 is licensed separately** and is not installed by these commands.

**Full portable instructions:** [New device setup and syncing](docs/NEW_DEVICE_SETUP.md) · [Developer environments](docs/DEVELOPMENT_SETUP.md) · [Windows LabVIEW M0 proof](docs/SETUP_AND_COMPATIBILITY.md).

## What is available today?

**Important branch distinction:** The default main branch remains the shared scaffold and documentation while these independent pull requests are open. A fresh clone of main does **not** automatically include the agents' implementations.

| Workstream | Development branch / pull request | Evidence / boundary |
| --- | --- | --- |
| Agent A — AI/Core | [PR #1](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/1) | Deterministic Add plan, strict validation, optional loopback Ollama; native mapping unverified |
| Agent B — Bridge | [PR #2](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/2) | Durable approved jobs, real MOCK_ONLY JSON reports, native blocked pending Windows M0 |
| Agent C — Desktop UI/QA | [PR #3](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/3) | PySide6 GUI and approval workflow; demo ports are fallback until lead integration |
| Design/integration | [PR #4](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/4) | UI redesign specification and integration-verification plan, not implementation |

In particular, Agent C's fallback UI is not automatically wired to Agent A/B: the lead still needs to integrate the actual PlannerPort and BuilderPort factories or a composition root.

### Test the current UI branch on Linux

On a **new clone**, rather than expecting UI source on main, create an isolated UI worktree from the remote branch:

    git fetch origin
    git worktree add --track -b agent/ui-qa ../labview-ai-ui origin/agent/ui-qa
    cd ../labview-ai-ui
    bash scripts/setup_omarchy.sh
    QT_QPA_PLATFORM=offscreen .venv/bin/python -m labview_ai.ui --smoke
    .venv/bin/python -m labview_ai.ui --skip-probe

Run these commands only if the branch is not already checked out elsewhere in the same clone. Use git worktree list to inspect existing worktrees; see the detailed new-device guide for existing branches and Windows examples.

**Expected on Linux:** a GUI that can plan a supported Add template after explicit review and show MOCK_ONLY after approval. No .vi is generated. A smoke test proves window startup, not real LabVIEW or full A/B/C integration.

## Intended architecture

~~~mermaid
flowchart TD
    U[PySide6 UI] --> P[PlannerPort: template / optional local Ollama]
    K[(Approved local reference metadata)] --> P
    P --> S[Versioned VI-spec JSON]
    S --> V[Schema, graph, type and safety validation]
    V -->|Explicit approval| B[BuilderPort job bridge]
    B --> M[Linux/Windows mock report: MOCK_ONLY]
    B -. Only after Windows M0 proof .-> N[Real LabVIEW 2019 VI Scripting builder]
    N -. Future verified result .-> F[Native editable .vi + evidence]
~~~

## Platform capability

| Feature | Omarchy / Linux | Windows without NI | Windows + verified LabVIEW 2019 |
| --- | --- | --- | --- |
| Python tests, planning, UI | Intended, with installed deps | Intended, with installed deps | Intended |
| Local Ollama | Optional | Optional | Optional |
| Approved MOCK_ONLY build | Yes after bridge integration | Yes after bridge integration | Yes |
| Real editable .vi generation | No | No | **Blocked until M0 proof and implementation** |
| myRIO deployment or motor operation | No | No | Separately supervised and unimplemented |

The native builder is **not** unlocked merely by installing LabVIEW on Windows. The Windows proof must establish that LabVIEW 2019 can create, save, reopen and functionally test an Add VI, after which a runner can be reviewed and implemented.

## Documentation

- [New computer setup and synchronization](docs/NEW_DEVICE_SETUP.md)
- [Developer environment / agent worktrees](docs/DEVELOPMENT_SETUP.md)
- [Agent rules and ownership](AGENTS.md) and [three-agent instructions](docs/agents/START_HERE.md)
- [Architecture](docs/ARCHITECTURE.md), [requirements](docs/REQUIREMENTS.md), [VI specification](docs/VI_SPECIFICATION.md), [bridge protocol](docs/INTEGRATION_PROTOCOL.md)
- [Security and privacy](docs/SECURITY_AND_PRIVACY.md), [tests](docs/TEST_STRATEGY.md), [roadmap](docs/ROADMAP.md)
- [LabVIEW 2019 / myRIO dataset source inventory](knowledge/datasets/myrio_labview/README.md) — researched sources and license/ingestion checklist (not downloaded training data)
- [Windows LabVIEW preflight](docs/SETUP_AND_COMPATIBILITY.md), [references](docs/REFERENCES.md)

Canonical spec: [schema](schemas/vi-spec.v1.schema.json) and [non-executable Add example](examples/add-two-numbers.v1.json).

## Cost, license and privacy

Python toolchain and local planning/mock workflow require no paid model API. Local Ollama/model licensing and machine capacity must be evaluated separately. LabVIEW itself requires a valid license; this repository does not provide one. No license has been selected for project-authored source. Never commit credentials, model weights, private team source manuals, proprietary NI/Studica binaries, .venv, or generated native LabVIEW files.
