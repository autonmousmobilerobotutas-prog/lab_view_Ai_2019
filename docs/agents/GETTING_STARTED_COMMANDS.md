# Quick command cards — any Omarchy or Windows device

The actual GitHub repository must be **cloned**; ZIP downloads lack Git history. The original developer's home directory is not required on other machines. See [new-device setup](../NEW_DEVICE_SETUP.md) for instructions and troubleshooting.

## Omarchy: first clone and verify

~~~bash
sudo pacman -S --needed git uv
uv python install 3.12
mkdir -p "$HOME/Projects"
cd "$HOME/Projects"
git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git
cd lab_view_Ai_2019
bash scripts/setup_omarchy.sh
.venv/bin/python scripts/doctor.py
.venv/bin/python -m pytest -q
~~~

If uv is already installed, skip its pacman installation. Python 3.15 is not supported; keep system Python untouched.

## Windows PowerShell: clone and verify

~~~powershell
New-Item -ItemType Directory -Force -Path "$HOME\Projects" | Out-Null
Set-Location "$HOME\Projects"
git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git
Set-Location .\lab_view_Ai_2019
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
.\.venv\Scripts\python.exe scripts\doctor.py
.\.venv\Scripts\python.exe -m pytest -q
~~~

Install Git and Python 3.12 or uv beforehand. NI LabVIEW is not installed by Python setup.

## Three already-pushed agent branches: view them on a new device

~~~bash
git fetch origin
git worktree list
git worktree add -b review-ai ../review-ai origin/agent/ai-core
git worktree add -b review-bridge ../review-bridge origin/agent/labview-bridge
git worktree add -b review-ui ../review-ui origin/agent/ui-qa
~~~

Each worktree must run its **own** Linux or Windows setup script to create its own .venv. Do not create those review branches if they already exist. For a collaborator who will **push** onto an agent branch, coordinate a single branch writer and use the existing remote tracking branch rather than an independent review branch.

## Run the current UI branch on Omarchy

~~~bash
cd ../review-ui
bash scripts/setup_omarchy.sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m labview_ai.ui --smoke
.venv/bin/python -m labview_ai.ui --skip-probe
~~~

On Windows use the PowerShell setup script and .venv\Scripts\python.exe -m labview_ai.ui --skip-probe. Smoke/UI demo does not prove native VI generation.

## Continue development

- Agent A: [PROMPT_AGENT_A_AI_CORE.md](PROMPT_AGENT_A_AI_CORE.md)
- Agent B: [PROMPT_AGENT_B_LABVIEW_BRIDGE.md](PROMPT_AGENT_B_LABVIEW_BRIDGE.md)
- Agent C: [PROMPT_AGENT_C_UI_QA.md](PROMPT_AGENT_C_UI_QA.md)
- Lead: own shared contracts, packaging, integration and reviewed merge sequence.

To test work on any branch: run pytest, Ruff, compileall and doctor using that branch's .venv interpreter. Main remains a scaffold until the open pull requests are reviewed and merged.

**GitHub:** https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019
