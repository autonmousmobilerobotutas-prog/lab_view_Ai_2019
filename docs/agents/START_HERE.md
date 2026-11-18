# Three-agent launch plan

**Purpose:** Coordinate three development agents efficiently, starting on Omarchy, with Windows-native LabVIEW work gated separately.

## Full-stack robot assistance design handoff (new scope)

The original three-agent plan below focused on the LabVIEW Copilot MVP. **For all kit/component assistance**, now also read [whole-robot design](../design/START_HERE.md), [physical placement](../design/PHYSICAL_CAD_AND_PLACEMENT.md), [electrical and I/O](../design/ELECTRICAL_POWER_AND_IO.md), [proactive UX](../design/ASSISTANT_BEHAVIOR_AND_UX.md), [test matrix](../design/TEST_MATRIX.md), and [full-stack agent execution/ownership plan](FULL_STACK_IMPLEMENTATION_AGENTS.md).

**Do not run old "three agents start from main" commands unchanged** for the new feature: the full-stack implementation branch/PR #6 was still open when this design was prepared. First integrate the reviewed base, freeze a common SHA, and assign new specialist-owned paths. The future mechanical/electrical/navigation agent lanes are *proposed*, not silently active.

## First: classify your local directory
The user's existing directory is:

    /home/aksm/Projects/lab_view_Ai_2019-main1/lab_view_Ai_2019-main

Run:

~~~bash
cd /home/aksm/Projects/lab_view_Ai_2019-main1/lab_view_Ai_2019-main
git rev-parse --is-inside-work-tree
git remote -v
~~~

If the first command fails, this is probably a GitHub ZIP extraction **without .git history**. Keep that folder intact. Make a new Git clone alongside it:

~~~bash
cd /home/aksm/Projects/lab_view_Ai_2019-main1
git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git lab_view_Ai_2019-dev
cd lab_view_Ai_2019-dev
~~~

If it is already a real clone, continue using the original path. Do not copy .venv between folders.

## Preparation

~~~bash
git fetch origin
git switch main
git pull --ff-only origin main
bash scripts/setup_omarchy.sh
.venv/bin/python scripts/doctor.py
~~~

On Omarchy, terminal command 'python3' must point to a Python version supported by the dependencies; the bootstrap prefers python3.12 if installed and otherwise uses python3. If a system Python version fails dependency compatibility, install a supported Python interpreter (for example Python 3.12 using a trusted version manager) without modifying system Python.

## Use exactly three isolated agents

~~~bash
# Run from the main Git clone (NOT from a ZIP extraction)
git worktree add -b agent/ai-core ../lv-agent-ai-core main
git worktree add -b agent/labview-bridge ../lv-agent-labview-bridge main
git worktree add -b agent/ui-qa ../lv-agent-ui-qa main

bash ../lv-agent-ai-core/scripts/setup_omarchy.sh
bash ../lv-agent-labview-bridge/scripts/setup_omarchy.sh
bash ../lv-agent-ui-qa/scripts/setup_omarchy.sh
~~~

**Each worktree has its OWN .venv.** Do not reuse the .venv in the main checkout. Agents may all use the same local Ollama service, but only the core agent owns LLM integration.

Start each coding agent with the exact dedicated prompt:
- [Agent A: AI Core](PROMPT_AGENT_A_AI_CORE.md)
- [Agent B: LabVIEW Bridge](PROMPT_AGENT_B_LABVIEW_BRIDGE.md)
- [Agent C: UI and QA](PROMPT_AGENT_C_UI_QA.md)

Agent 1 works in ../lv-agent-ai-core, Agent 2 in ../lv-agent-labview-bridge, Agent 3 in ../lv-agent-ui-qa. Each agent must follow AGENTS.md.

## Execution order to avoid blocking

**Wave 0 (lead, already documented):** Freeze schema and Python ports. Agents may begin simultaneously against the frozen contracts.

**Wave 1 (parallel on Omarchy):**
- A: typed spec parsing/validation, offline Ollama client and retrieval interfaces (mocked tests).
- B: file-queue adapter, safe path/manifest handling and mock builder (NO real .vi claims); Windows M0 instructions.
- C: PySide6 UI, dependency-injected fake ports, state/status handling and UI smoke tests.

**Wave 2 (merge in order):** A → B → C, resolving import and packaging issues after each merge. No agent merges its own PR.

**Wave 3 (Windows required):** Agent B executes LabVIEW 2019 M0 proof in Windows. Only after evidence: real Builder.vi, native validation, Windows integration.

**Wave 4:** Offline prompt-to-native Add VI, then approved Studica templates. See docs/ROADMAP.md.

## Lead integration commands

~~~bash
git switch main
git fetch origin
# Review GitHub PRs and merge after checks; do not blindly git merge unreviewed branches.
git pull --ff-only origin main
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
.venv/bin/python scripts/doctor.py
~~~

## What “done” means

The repository passes tests, main has green offline checks, UI displays accurate MOCK vs NATIVE status, no unintended file ownership overlap, and Windows LabVIEW capability is explicitly marked unverified until demonstrated. See [Definition of Done](ACCEPTANCE_AND_HANDOFF.md).

## Important
The tool is designed to have cross-platform Python UI/core code. **Native LabVIEW 2019 generation cannot be tested or executed on Omarchy.** To generate actual LabVIEW 2019 VIs, run the native bridge on a compatible Windows LabVIEW workstation, or connect to one through a separately designed trusted interface (not in the MVP).