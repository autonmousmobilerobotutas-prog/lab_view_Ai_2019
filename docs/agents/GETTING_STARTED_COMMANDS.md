# Quick command cards

## Omarchy — original folder
~~~bash
cd /home/aksm/Projects/lab_view_Ai_2019-main1/lab_view_Ai_2019-main
git rev-parse --is-inside-work-tree || echo "ZIP extraction: create separate clone"
bash scripts/setup_omarchy.sh
.venv/bin/python scripts/doctor.py
~~~

## Omarchy — Git clone (if the original folder is a ZIP)
~~~bash
cd /home/aksm/Projects/lab_view_Ai_2019-main1
git clone https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019.git lab_view_Ai_2019-dev
cd lab_view_Ai_2019-dev
bash scripts/setup_omarchy.sh
~~~

## Three independent agent branches
Run from actual **clone**, after pulling main:

~~~bash
git fetch origin
git switch main
git pull --ff-only origin main
git worktree add -b agent/ai-core ../lv-agent-ai-core main
git worktree add -b agent/labview-bridge ../lv-agent-labview-bridge main
git worktree add -b agent/ui-qa ../lv-agent-ui-qa main
for dir in ../lv-agent-ai-core ../lv-agent-labview-bridge ../lv-agent-ui-qa; do
    (cd "$dir" && bash scripts/setup_omarchy.sh)
done
~~~

Do not rerun worktree add after branches already exist. First inspect git worktree list.

## Launch prompts
1. Open ../lv-agent-ai-core in Agent A terminal/editor; paste PROMPT_AGENT_A_AI_CORE.md.
2. Open ../lv-agent-labview-bridge in Agent B terminal/editor; paste PROMPT_AGENT_B_LABVIEW_BRIDGE.md.
3. Open ../lv-agent-ui-qa in Agent C terminal/editor; paste PROMPT_AGENT_C_UI_QA.md.

## Local verification
~~~bash
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
.venv/bin/python scripts/doctor.py
~~~

## Windows
~~~powershell
cd C:\Projects\lab_view_Ai_2019
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\doctor.py
~~~

## Clone repository
https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019
