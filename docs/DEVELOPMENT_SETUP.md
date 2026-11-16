# Development environment setup — Omarchy and Windows

## Important platform fact
**The cross-platform Python application can be developed on Omarchy (Arch-based Linux) and Windows. A genuine LabVIEW 2019 VI Scripting builder needs a compatible Windows LabVIEW 2019 installation.** Do not install or claim NI myRIO Toolkit operation on Linux merely because the Python tests pass.

## Existing Omarchy location
The user's current project location:

    /home/aksm/Projects/lab_view_Ai_2019-main1/lab_view_Ai_2019-main

Enter it, and check whether it has Git history:

~~~bash
cd /home/aksm/Projects/lab_view_Ai_2019-main1/lab_view_Ai_2019-main
git rev-parse --is-inside-work-tree
git remote -v
~~~

If it is a GitHub ZIP extract (no .git), do not destroy it. Clone the real repository alongside it instead:

~~~bash
cd /home/aksm/Projects/lab_view_Ai_2019-main1
git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git lab_view_Ai_2019-dev
cd lab_view_Ai_2019-dev
~~~

If it is already a Git clone, stay in the existing folder and pull the current main branch:

~~~bash
git fetch origin
git switch main
git pull --ff-only origin main
~~~

## Omarchy / Arch Linux dependencies
Install a supported Python interpreter and essential tools. Use distro packages where possible; on Omarchy, refer to your current package management policy. For typical Arch:

~~~bash
sudo pacman -S --needed git python python-pip
~~~

Prefer Python **3.12** when available; the bootstrap uses python3.12 or python3. Python 3.11–3.14 is declared at packaging level, but individual dependency compatibility must be tested against the selected interpreter. If Python 3.12 is unavailable through pacman, use a trusted Python version manager or official interpreter without replacing system Python.

### Create project-local virtual environment

~~~bash
cd /home/aksm/Projects/lab_view_Ai_2019-main1/lab_view_Ai_2019-main
bash scripts/setup_omarchy.sh
.venv/bin/python scripts/doctor.py
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
~~~

If working from the sibling Git clone, replace the cd path above with the clone's path. Setup creates **.venv inside the working directory**. It should be ignored by Git and never committed.

Activate only if you prefer interactive commands:

~~~bash
source .venv/bin/activate
python --version
deactivate
~~~

The virtual environment setup needs internet initially to install packages. Afterward, basic tests and application runtime can operate offline; downloading a chosen Ollama model is a separate one-time operation.

## Windows development

Use a **separate Windows Git clone** under a Windows-native path such as C:\Projects\lab_view_Ai_2019; do not copy the Linux .venv.

~~~powershell
git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git C:\Projects\lab_view_Ai_2019
cd C:\Projects\lab_view_Ai_2019
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
.\.venv\Scripts\python.exe scripts\doctor.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
~~~

ExecutionPolicy Bypass here is scoped to the launched PowerShell process; it is not a request to disable the machine's policy globally. Alternatively run from an existing approved PowerShell session with the correct permissions.

**Windows LabVIEW preflight:** See docs/SETUP_AND_COMPATIBILITY.md. A Python 64-bit process is acceptable for the local file-job bridge even when LabVIEW+myRIO Toolkit requires LabVIEW 2019 32-bit, because Python is **not** loading LabVIEW DLLs directly.

## Dependencies

- Editable install through pyproject.toml.
- PySide6 for UI, installed by the setup scripts through optional ui extra.
- pytest and ruff for offline test/quality checks.
- Local Ollama is optional until agent A integrates it; do not hardcode a paid cloud API.
- The NI LabVIEW application, toolkit and Studica binaries are separately installed/licensed and **not** pip packages.

## Platform matrix

| Feature | Omarchy Linux | Windows without NI | Windows + verified LabVIEW 2019 |
|---|---|---|---|
| Python IR/schema tests | Yes | Yes | Yes |
| Local Ollama (supported hardware) | Yes | Yes | Yes |
| RAG planning | Yes | Yes | Yes |
| Desktop PySide6 UI | Yes | Yes | Yes |
| Fake/mock bridge | Yes | Yes | Yes |
| Real native .vi generation | NO | NO | After M0 proof |
| myRIO target deployment | NO | NO | Separate approvals and hardware testing |

## Troubleshooting
- pip "externally managed environment": run the .venv interpreter; never use sudo pip.
- Python unsupported: select Python 3.12 with a version manager, then remove/recreate only your local .venv after confirming what it contains.
- UI fails under Wayland: test QT_QPA_PLATFORM=xcb or QT_QPA_PLATFORM=offscreen for headless tests; check system Qt plugins.
- VS Code or another editor points to system Python: select the repository's .venv interpreter.
- Repo is a ZIP extract: use a real Git clone to enable branches, pushes and worktrees.
- Three agents use worktrees: EACH worktree must run its own bootstrap, as .venv files are not portable across folder moves.
