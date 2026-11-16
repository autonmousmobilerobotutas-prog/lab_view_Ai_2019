# Set up LabVIEW AI Copilot 2019 on another computer

These instructions work for a **new Omarchy Linux machine**, a different Linux workstation using an appropriate package manager, or a **Windows computer**. They do not assume the original developer's username or project directory.

**Source of truth:** https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019  
**Version policy:** Python >=3.11 and <3.15, prefer 3.12. Do not use an unsupported system Python 3.15.  
**Current limitation:** Real native VI creation is unimplemented/unverified pending a Windows LabVIEW 2019 M0 proof.

## Before starting

1. Ensure you have permission to access the private GitHub repository. Authenticate through Git Credential Manager, GitHub CLI, or your organization's approved method if prompted. Never paste tokens into documentation or repository files.
2. Install Git and a supported Python, or install uv to manage Python 3.12 without replacing the system interpreter.
3. Use a **new Git clone**, not a downloaded GitHub ZIP. ZIPs do not include .git history, Git branches or remote sync.
4. Keep original VIs, proprietary Studica/NI files, model weights, Ollama cache and secrets separate from the repository.
5. Have access to the network for the initial clone and dependency installation. Once installed, the approved local workflow can run offline; optional Ollama model downloads are separate.

## Omarchy / Arch Linux — first-time clone

From a terminal on the **new device**:

~~~bash
sudo pacman -S --needed git uv
uv python install 3.12
mkdir -p "$HOME/Projects"
cd "$HOME/Projects"
git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git
cd lab_view_Ai_2019

bash scripts/setup_omarchy.sh
.venv/bin/python --version
.venv/bin/python scripts/doctor.py
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
.venv/bin/python -m compileall -q src
~~~

Notes:
- Running uv python install 3.12 does not replace Omarchy system Python 3.15.
- The setup script prefers uv-managed Python 3.12 if uv is installed. Otherwise it looks for a supported system interpreter; it does not require sudo pip.
- If an existing .venv was built using unsupported Python, rename that specific environment first and recreate it. Do **not** delete the whole source directory.
- If you already have uv through mise, installing a second copy from pacman is unnecessary. Check command -v uv first.

## Windows 10/11 — first-time clone (PowerShell)

Install Git and either Python 3.12 (with the Python launcher) or uv. Refer to the official installation instructions for Git, Python and uv. Then:

~~~powershell
New-Item -ItemType Directory -Force -Path "$HOME\Projects" | Out-Null
Set-Location "$HOME\Projects"
git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git
Set-Location .\lab_view_Ai_2019

powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe scripts\doctor.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m compileall -q src
~~~

Windows installation requirements:
- The repository should live in a Windows-native folder such as $HOME\Projects, **not** inside an extracted Linux .venv.
- A separate Windows .venv is created automatically. Never copy the Linux environment to Windows or vice versa.
- Python used by the file-based bridge may be 64-bit while the relevant NI myRIO 2019 toolchain requires **LabVIEW 2019 32-bit**; do not conflate Python bitness with LabVIEW bitness.
- Windows **without** an installed and validated LabVIEW still supports Python-only development and mock testing.
- LabVIEW, NI toolkits, and Studica VIs are separately installed, licensed and verified. They are not Python pip dependencies.
- Running the Windows setup does **not** constitute an M0 proof or enable native generation. See [the Windows preflight](SETUP_AND_COMPATIBILITY.md).

## Verify Git and branch state on any computer

~~~bash
git status
git branch --show-current
git remote -v
git fetch origin --prune
git log -1 --oneline
~~~

A private GitHub repo may require login before the clone/fetch works. A clean clone of main contains only **merged** work. At publication time Agents A/B/C implementations exist in separate open pull requests. See README for direct PR links.

### View or test a development agent branch without changing main (Linux)

~~~bash
# From the clone root:
git fetch origin
git worktree list
git worktree add --track -b agent/ui-qa ../labview-ai-ui origin/agent/ui-qa
cd ../labview-ai-ui
bash scripts/setup_omarchy.sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m labview_ai.ui --smoke
.venv/bin/python -m labview_ai.ui --skip-probe
~~~

If Git says the branch already exists or is checked out, **do not** rerun worktree add -b; locate its current directory using git worktree list. You can also make a uniquely named local trial branch:

~~~bash
git worktree add -b review-ui-on-this-device ../labview-ai-ui origin/agent/ui-qa
~~~

Use only one of the two worktree creation commands.

### Windows PowerShell: test the UI branch

~~~powershell
git fetch origin
git worktree add -b review-ui-on-windows ..\labview-ai-ui origin/agent/ui-qa
Set-Location ..\labview-ai-ui
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
.\.venv\Scripts\python.exe -m labview_ai.ui --smoke
.\.venv\Scripts\python.exe -m labview_ai.ui --skip-probe
~~~

These commands preview Agent C work in isolation. The UI may use its own explicitly labelled fallback demo until the lead integrates the planner and bridge modules.

## Agent development on a new device

There is no need to copy worktrees from the first computer. On the new clone, fetch the actual remote agent branches:

~~~bash
git fetch origin
git branch -r
git worktree add -b review-ai-on-device ../labview-ai-core origin/agent/ai-core
git worktree add -b review-bridge-on-device ../labview-ai-bridge origin/agent/labview-bridge
git worktree add -b review-ui-on-device ../labview-ai-ui origin/agent/ui-qa
~~~

**Each worktree needs its own .venv**, installed by running its platform setup script from within that worktree. Never run multiple coding agents against the same branch/directory simultaneously. If an agent needs to **push** back to its own remote branch, use its actual tracking branch and coordinate single-writer ownership; the sample review branches above are for isolated inspection, not automatic pushing.

## Updating work on multiple devices

### Get changes made elsewhere

~~~bash
git fetch origin
git status
git switch main
git pull --ff-only origin main
~~~

Run this only from a main worktree with a clean working tree. An agent worktree should remain on its own branch and fetch/rebase only after verifying it has no unpublished work.

### Share your own changes

~~~bash
git status
git add <specific-files>
git commit -m "Describe the change"
git push -u origin <your-feature-branch>
~~~

Do not push directly to main. Open a pull request and wait for review. Never commit .venv, model weights, passwords, NI binaries or native .vi files.

## Portable storage and privacy

| Should sync via GitHub | Must be recreated or installed per machine | Should remain private / separately backed up |
| --- | --- | --- |
| Source .py, .md, schemas, non-sensitive tests | .venv and installed Python wheels | Original/proprietary .vi/.lvproj and Studica manuals |
| Versioned config templates and example JSON | Python 3.12 through uv/installer | Model files, credentials, private datasets |
| Branches, commits and reviewed PRs | Ollama runtime, chosen model, LabVIEW software | Workspace build artifacts and hardware evidence |

### What not to expect

- Cloning main does not include unmerged Agent A, B or C work.
- A successful pytest run does not prove a functional UI or real .vi generation.
- A UI build status MOCK_ONLY means **no actual .vi**, even on Windows.
- Windows LabVIEW 2019 native BuilderProbe and verification must occur separately, with reviewed evidence.

## Troubleshooting

| Symptom | Cause / action |
| --- | --- |
| not a git repository | You are inside a ZIP extract or wrong folder; clone the repository using Git |
| Python 3.15 unsupported | Run uv python install 3.12, then recreate only the local .venv using setup script |
| .venv/bin/activate missing | Every clone/worktree needs a separate environment; run its setup script |
| Wrong Python in editor | Select the clone/worktree's .venv interpreter |
| UI module not found on main | UI exists in agent/ui-qa PR #3 until merged |
| GitHub authentication error | Check access to the private repo and configured credential helper |
| GUI does not render on Wayland | Run a headless smoke test first; inspect Qt runtime/platform plugin and window environment |
| No Ollama process | Template-based planner is not a real LLM; Ollama is optional and must be configured |
| Native VI cannot be produced | Expected until the separate Windows LabVIEW 2019 M0 proof and builder implementation |

Related documents: [Development setup](DEVELOPMENT_SETUP.md), [Agent start](agents/START_HERE.md), [M0 native proof](SETUP_AND_COMPATIBILITY.md).
