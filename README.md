# LabVIEW AI Copilot 2019

**Status:** Cross-platform Python assistant with LabVIEW planning / MOCK_ONLY bridge and a new evidence-linked **whole-robot inventory and offline engineering question helper**. **Native editable LabVIEW VI generation and robot hardware control are not verified or implemented.**
**Repository:** https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019

Local-first companion for planning, reviewing and eventually building native LabVIEW 2019 VIs. The intended stack uses Python, PySide6, optional local Ollama, a validated JSON VI specification, and a reviewed LabVIEW 2019 VI Scripting builder. NI myRIO-1900 / Studica robotics support is a future separately verified milestone.

> Independent student project, not affiliated with NI, Nigel AI or Studica. Do not auto-run, deploy, energize motors or modify original VIs. An approved MOCK_ONLY JSON report is **not** a native LabVIEW .vi.

## Complete kit + proactive agent design (November 18, 2026)

**Agent-ready mechanical/electrical/robotics/UX blueprint:** [START HERE — full robot design](docs/design/START_HERE.md).

This design covers **the entire current robot and kit** rather than only AI VI generation: four motor brackets/bracing and wheel orientation, frame/gantry/lift, battery / myRIO / MD2 / navX / camera physical placement, encoder/I/O mapping, power and safe stop, ROS 2 navigation and simulation, ball detection, gripper sequencing, source-grounded troubleshooting, report/logbook, and local knowledge retrieval.

Key references: [CAD and mounting/placement](docs/design/PHYSICAL_CAD_AND_PLACEMENT.md) · [power, motor drivers and pins](docs/design/ELECTRICAL_POWER_AND_IO.md) · [navigation/vision/manipulation](docs/design/ROBOTICS_CONTROL_AND_PERCEPTION.md) · [proactive answer behavior](docs/design/ASSISTANT_BEHAVIOR_AND_UX.md) · [knowledge ingestion](docs/design/KNOWLEDGE_AND_EVIDENCE_PIPELINE.md) · [test matrix](docs/design/TEST_MATRIX.md) · [agent handoff](docs/agents/FULL_STACK_IMPLEMENTATION_AGENTS.md) · [GitHub issue board](docs/agents/FULL_ROBOT_ISSUE_BOARD.md).

**Machine-readable preliminary layout:** [design/robot/layout_concept.v1.json](design/robot/layout_concept.v1.json), constrained by [JSON schema](schemas/robot-layout-concept.v1.schema.json) and [design tests](tests/design/test_robot_layout_concept.py). **Not approved CAD or a real electrical schematic.** All numerical fit, board quantities, wheel axes and mechanical loads must be confirmed physically.

**Dependency:** This documentation branch is based on the unmerged full-stack implementation upgrade branch / PR #6; it must be integrated in that order. Described assistant capabilities are **planned** unless separately implemented/tested. Current hardware control and native VI generation are not verified.

## Expanded project: a complete autonomous-robot engineering assistant

The project is **not limited to LabVIEW VI creation**. It supports the *entire* team's autonomous pick-and-carry robotics workflow: Studica kit inventory, NI myRIO, four geared motors, MD2/VNH5019 drivers, sensors/navX, camera, chassis/CAD, lift/gripper, ROS 2/SLAM planning, simulation, tests, report, presentation and logbook. Its documentation distinguishes **physically observed**, **team reported**, **proposed** and **verified by tests**.

**Implemented in the upgrade branch:** packaged 19-record evidence-aware kit inventory, read-only catalog API, offline `ask`/search/status CLI, **desktop Robot kit viewer and a separate `Ask robot` chat action**, and real `OfflinePlanner` + safe `BridgeBuilder` factory integration with the existing UI (explicitly MOCK_ONLY). These changes have not been proven on real myRIO or a native LabVIEW 2019 host.

```bash
python -m pip install -e ".[ui,dev]"
python -m labview_ai.robot status
python -m labview_ai.robot find md2
python -m labview_ai.robot ask "How do I connect MD2 power?"
python -m labview_ai.robot gaps
python -m pytest -q tests/robot tests/test_integrated_factories.py
```

Read the [full-stack robot assistant architecture](docs/FULL_STACK_ROBOT_ASSISTANT.md), [physical / Drive evidence baseline](docs/ROBOT_HARDWARE_BASELINE.md), [upgrade roadmap](docs/ROBOT_ASSISTANT_UPGRADE_ROADMAP.md), and [kit inventory guide](knowledge/robot/README.md). The existing [LabVIEW example dataset research](knowledge/datasets/myrio_labview/README.md) is one part of this wider knowledge system.

**Roadmap boundary:** general LLM-powered multi-domain chat/router, electrical pinout checker, CAD analysis, connected Drive syncing, ROS 2 navigation and hardware diagnostics are designed but **not yet implemented**. The available CLI is an offline deterministic reference helper, not a general-purpose autonomous agent.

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

**Branch update:** PRs #1–#4 were merged into `main` on 2026-11-17. The upgrade branch adds factory integration and the robot catalog. The original PR descriptions remain linked as implementation history; only actual runtime checks establish cross-component correctness.

| Workstream | Merged pull request / implementation | Evidence / boundary |
| --- | --- | --- |
| Agent A — AI/Core | [PR #1](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/1) | Deterministic Add plan, strict validation, optional loopback Ollama; native mapping unverified |
| Agent B — Bridge | [PR #2](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/2) | Durable approved jobs, real MOCK_ONLY JSON reports, native blocked pending Windows M0 |
| Agent C — Desktop UI/QA | [PR #3](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/3) | PySide6 GUI and approval workflow; demo ports are fallback until lead integration |
| Design/integration | [PR #4](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/4) | UI redesign specification and integration-verification plan, not implementation |

The factory integration in this upgrade supplies the real offline core planner and real mock-only bridge to the UI's `load_ports()`; standalone UI demo fallbacks remain available only if those factories fail. Native VI generation remains blocked.

### Launch the integrated desktop (mock-only)

From an editable installation of this upgrade branch, run:

```bash
python -m labview_ai.ui --smoke
python -m labview_ai.ui --skip-probe
```

Linux headless smoke tests may need `QT_QPA_PLATFORM=offscreen`. The startup UI is a development build: planning the approved Add fixture and producing an approved **MOCK_ONLY** job report is not native VI creation.

## LabVIEW VI subproject architecture (one module of the robot assistant)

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
