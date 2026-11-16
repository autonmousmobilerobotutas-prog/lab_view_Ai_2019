# Development environment — Omarchy Linux and Windows

**Use [NEW_DEVICE_SETUP.md](NEW_DEVICE_SETUP.md) for the full instructions on any new computer.** This page explains developer conventions and how not to confuse unmerged branches, Python versions or native LabVIEW capability.

## Supported platforms and dependencies

- Python **3.11–3.14**; recommended **3.12**. Omarchy system Python 3.15 is outside pyproject.toml's supported range.
- Omarchy/Arch: use Git and uv to install Python 3.12 without replacing the system interpreter.
- Windows: use Git and Python 3.12 via py launcher, or Git and uv.
- Each repo clone and Git worktree owns a separate, untracked .venv.
- Initial installation requires internet access for packages; model downloads and NI installation are independent.
- PySide6, jsonschema, pydantic, httpx, platformdirs, pytest and Ruff are installed by the documented setup scripts.
- Python is not loading NI DLLs directly. Windows LabVIEW 2019 **32-bit** is the target for myRIO 2019 Toolkit compatibility; this is distinct from Python interpreter bitness.

## Quick setup on Omarchy

~~~bash
# Once per device if not installed already:
sudo pacman -S --needed git uv
uv python install 3.12

# From your cloned repository root:
bash scripts/setup_omarchy.sh
.venv/bin/python --version
.venv/bin/python scripts/doctor.py
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
~~~

If uv already exists via mise, do not needlessly install it again. The setup script should reuse an existing supported .venv, or create one via uv.

## Quick setup on Windows PowerShell

~~~powershell
# From your cloned repository root:
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
.\.venv\Scripts\python.exe scripts\doctor.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
~~~

Never copy .venv across machines or operating systems. Never use system-wide sudo pip.

## Agent worktrees

Read [AGENTS.md](../AGENTS.md) and [agent launch instructions](agents/START_HERE.md). Three agents own independent directories and Git branches:
- AI/Core: agent/ai-core
- LabVIEW bridge: agent/labview-bridge
- Desktop UI/QA: agent/ui-qa

For a **fresh clone**, use remote refs (not git worktree add -b agent/... main, which would start empty and ignore work that was already pushed):

~~~bash
git fetch origin
git worktree add -b review-ai ../review-ai origin/agent/ai-core
git worktree add -b review-bridge ../review-bridge origin/agent/labview-bridge
git worktree add -b review-ui ../review-ui origin/agent/ui-qa
~~~

Those review branches are appropriate for inspection on a new device. To continue writing to an agent's remote branch, establish exclusive branch ownership and tracking separately. If Git reports the branch already exists, inspect git worktree list first.

## Tests vs capability

| Evidence | What it means |
| --- | --- |
| python scripts/doctor.py | Interpreter/dependencies/schema/repository baseline only |
| pytest / ruff / compileall | Unit/code checks of files present on that branch |
| PySide6 --smoke | UI initializes, no native VI evidence |
| UI Plan → Approve → MOCK_ONLY | Simulated workflow; no native VI |
| Windows LabVIEW BuilderProbe | Native functionality only when actually demonstrated and reviewed |

As of this document's version, main is a scaffold while PRs #1, #2 and #3 remain separate. Agent C's current UI does not necessarily consume Agent A/B; factories/composition root and resource packaging remain lead-owned integration work. Never represent a fallback as verified AI or real VI generation.

## M0 Windows gate

Read [SETUP_AND_COMPATIBILITY.md](SETUP_AND_COMPATIBILITY.md). A verified LabVIEW 2019 installation and VI Scripting probe is **required but not sufficient**: the native bridge runner remains to be implemented and reviewed.

## Troubleshooting

- git rev-parse failure: find the real Git clone; ZIP extraction cannot use worktrees.
- Python 3.15: choose uv-managed 3.12; do not alter system Python.
- Missing activate script: first run setup inside that **specific** worktree.
- .venv Python unsupported: rename only that environment before re-creating it.
- UI absent on main: use agent/ui-qa branch until merged.
- Native .vi absent: this is expected on Linux, Windows without NI, and Windows before M0/native runner.
