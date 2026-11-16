# LabVIEW AI Copilot 2019 — desktop user guide

**What this app is today:** a local-first companion window for writing prompts,
reviewing declarative VI *plans*, approving them explicitly, and reading honest
build status. **What it is not:** a finished VI generator. On Omarchy/Linux it
runs in planning + `MOCK_ONLY` simulation mode. Native `.vi` creation only ever
happens on a Windows workstation where Agent B has demonstrated a working
LabVIEW 2019 builder — that demonstration does not exist yet.

Nothing in this guide claims affiliation with National Instruments or Nigel AI.

## Starting the app

~~~bash
# from the repository root, inside your worktree's virtual environment
.venv/bin/python -m labview_ai.ui

# headless start check (no window, no network I/O, prints a proof line)
QT_QPA_PLATFORM=offscreen .venv/bin/python -m labview_ai.ui --smoke
# optional: skip the local Ollama status refresh
.venv/bin/python -m labview_ai.ui --skip-probe
~~~

The window opens without LabVIEW, without NI software and without network
access. The only network the app ever attempts is a loopback status check of
your own Ollama at `127.0.0.1:11434` (disable it with `--skip-probe`).

## The three panes

| Pane | Purpose |
| --- | --- |
| **Project navigation** (left) | Select the target (`host` / `myrio_rt`), see per-target support notes, and read the empty-state folders "Verified VIs" and "Generated VIs" — both honestly empty until evidence exists. |
| **Chat / Plan review** (middle) | Write a prompt, run the planner, read the transcript, inspect the proposed outline (controls, indicators, nodes, connections), diagnostics and provenance, then approve. |
| **Build & Verification** (right) | Target, plan status, approval state, build state, validation ladder, job id, artifacts and full diagnostic/error text. |

A safety footer is always visible: *Build-only. Generated code is never
auto-deployed to physical motors. MOCK_ONLY reports contain no .vi file.*

## The happy path (and where it stops)

1. Pick a **target** in the toolbar combo (or click a target node in the tree).
2. Type a prompt and press **Ctrl+Enter** (or click *Plan*). This calls only the
   `PlannerPort`. **No build happens here — ever.**
3. Read the plan status:
   - `VALID` → the approve checkbox unlocks.
   - `DRAFT` → not validated, not buildable.
   - `BLOCKED` → read the diagnostics, press *Revise plan* and try again.
4. Tick **"I reviewed this plan and approve requesting a build"**, then press
   **Ctrl+Shift+Enter** (or *Approve and request build*). Only now is
   `BuilderPort.build(spec, approved=True)` called.
5. Read the result in the right pane. On this machine the result will be
   `MOCK_ONLY`: a simulated job report with **no `.vi` file**, no LabVIEW
   process and nothing sent to hardware.

## Status vocabulary (never over- or under-stated)

| State shown | What it really means |
| --- | --- |
| `DRAFT` | Planner produced a candidate that has **not** been validated. Not buildable. |
| `VALID` | Schema + semantic validation passed. Buildable *after* your approval. |
| `BLOCKED` | Rejected or missing required facts. The builder is never called. |
| `MOCK_ONLY` | Simulated job report. **No `.vi` was created.** |
| `QUEUED` / `BUILDING` | A real job was accepted/in progress (Windows bridge only). |
| `COMPLETED` | Native builder finished — check the validation level before trusting it. |
| `FAILED` / `BLOCKED` / `CANCELLED` | Explicit negative outcomes with full error text. |
| Validation ladder `NONE → SPEC_VALID → BUILT → LABVIEW_LOADABLE → RUNNABLE → FUNCTIONALLY_TESTED → HARDWARE_VALIDATED` | Each rung requires its own evidence. `MOCK_ONLY` never advances the ladder. |

See [STATUS_AND_SAFETY.md](STATUS_AND_SAFETY.md) for the full rules the UI
enforces.

## Offline and missing-Ollama behaviour

- The top bar always shows the active ports, e.g.
  `Planner: offline template demo (deterministic, template-based, NOT AI) ·
  Builder: offline mock demo (MOCK_ONLY, creates no .vi)`.
- If Ollama is not running, the banner under the title says so and explains
  that planning falls back to the labelled offline template demo. The demo
  planner handles only a few keyword templates (add/sum, plus safety blocks);
  everything else is `BLOCKED` with an explicit "no model configured" reason.
- Press **Refresh status** to re-check `127.0.0.1:11434` (loopback only).

## Keyboard controls

| Key | Action |
| --- | --- |
| **Ctrl+Enter** | Plan the current prompt |
| **Ctrl+Shift+Enter** | Approve the reviewed valid plan and request a build |
| **Tab / Shift+Tab** | Move between prompt, plan controls and build controls |
| **Ctrl+Enter in the prompt** | Same as the *Plan* button (application-wide shortcut) |
| **Escape-free cancel** | Use the *Request cancel (software only)* button |

All primary controls have accessible names and descriptions for screen readers,
and every state is expressed as text (never colour alone).

## Cancellation — what it is and is not

*Request cancel* sets a flag the background worker checks before and after the
blocking call. An in-flight call finishes first, then its result is discarded.
The UI says **"CANCEL REQUESTED — waiting for the in-flight call to return"**
and states that this is **not an emergency stop** and does not stop, brake or
make safe any hardware. For robot work, use your own physical safety measures.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| `Ollama: NOT RUNNING` | Start Ollama locally, or continue with the offline template demo (limited, labelled). |
| Plan is `BLOCKED` | Read the diagnostics list — it names the exact rejected element. Press *Revise plan*. |
| Approve button stays disabled | Only a `VALID` plan with a ticked review checkbox enables it. A draft or blocked plan never does. |
| `MOCK_ONLY` result | Expected on Linux and on any machine without a verified native builder. No `.vi` exists; this is not a failure of your prompt. |
| Unexpected error dialog | Details are also written to stderr; the *Diagnostics / error details* pane keeps the traceback text for inspection. |

## Where to go next

- Packaging: [../../packaging/README.md](../../packaging/README.md)
- State/safety rules: [STATUS_AND_SAFETY.md](STATUS_AND_SAFETY.md)
- Project architecture: [../../docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md)
