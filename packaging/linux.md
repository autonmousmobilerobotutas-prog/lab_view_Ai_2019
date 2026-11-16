# Linux (Omarchy) packaging — planning + MOCK_ONLY mode

On Linux the app runs in **planning and simulation mode**. It can produce and
validate VI *specs*, but it never creates a `.vi` file. This is the intended
behaviour, not a degraded install.

## Prerequisites

- Arch/Omarchy with Python 3.11–3.14 (3.12 preferred).
- The repository's own setup script (owned by the lead):
  `bash scripts/setup_omarchy.sh` inside your worktree — it creates the local
  `.venv` and installs `.[ui,dev]`.
- Optional: a local Ollama installation for model-backed planning. Without it
  the app uses the clearly-labelled offline template demo planner.

Never commit or copy the `.venv` into Git (hard rule 4); each worktree gets its
own.

## Verify the install

~~~bash
.venv/bin/python -m ruff check .
.venv/bin/python -m pytest -q                      # Qt tests run offscreen
QT_QPA_PLATFORM=offscreen .venv/bin/python -m labview_ai.ui --smoke
.venv/bin/python scripts/doctor.py
~~~

Expected `--smoke` output (exit code 0):

~~~text
SMOKE_OK title='LabVIEW AI Copilot 2019 — Desktop Companion (design build)' target=host plan='No plan yet — submit a prompt to plan.' build='IDLE — nothing requested' capability=Linux:False
~~~

`capability=Linux:False` is the honest value: native VI build is unavailable on
this platform.

## Running with a window

~~~bash
.venv/bin/python -m labview_ai.ui
~~~

Wayland/Hyprland sessions work with the default Qt platform plugin. Useful
flags:

| Flag | Effect |
| --- | --- |
| `--smoke` | Start, render for ~0.6 s, print the proof line, exit 0 (no network I/O) |
| `--skip-probe` | Do not check `127.0.0.1:11434` on startup |

## What the Linux build can and cannot do

| Can | Cannot |
| --- | --- |
| Plan prompts (offline template demo, or Agent A's real `PlannerPort` when merged) | Generate a native `.vi` |
| Validate and review specs, require approval | Run LabVIEW, VI Scripting or any NI runtime |
| Return `MOCK_ONLY` build reports with full explanations | Deploy anything to a myRIO or motors |
| Show offline/missing-Ollama states and error details | Make external network calls (loopback Ollama only) |

## Optional: freezing a Linux binary (experimental — not executed here)

~~~bash
.venv/bin/pip install pyinstaller          # add locally; not a project dependency
.venv/bin/pyinstaller --noconfirm --console \
  --name labview-ai-copilot \
  --collect-all PySide6 \
  packaging/pyinstaller/entry.py
~~~

**Status: experimental, not run, not verified.** If you package a binary,
verify afterwards that: the window starts, `--smoke`-equivalent status text is
correct, no NI/Windows import occurs, and PySide6/Qt LGPL obligations are met.

## Troubleshooting

- `qt.qpa.plugin: could not load the xcb platform plugin` → install Qt's xcb
  runtime libraries from Arch (`libxcb` family) or run with
  `QT_QPA_PLATFORM=offscreen` for headless checks.
- No Ollama → banner says so; planning falls back to the labelled offline
  template demo (not AI).
