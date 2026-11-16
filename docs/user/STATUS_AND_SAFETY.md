# Status model and safety rules the UI enforces

This document is the user-visible version of the honesty rules from
`AGENTS.md` and `docs/agents/SHARED_CONTRACTS.md`. The implementation lives in
`src/labview_ai/ui/states.py`; tests in `tests/ui/` assert these rules.

## Plan states (produced by the planner / Agent A)

| State | UI wording | Buildable? |
| --- | --- | --- |
| `draft` | DRAFT — candidate plan, not validated, not buildable | No |
| `valid` | VALID — schema + semantic validation passed, buildable after approval | Only after explicit approval |
| `blocked` | BLOCKED — rejected or missing required facts, not buildable | No |

A `draft` is **never** buildable: the approval checkbox and button stay
disabled regardless of user action, and the window re-checks the gate itself
before calling the builder (the button is not trusted as the only gate).

## Build states (produced by the bridge / Agent B)

| State | UI wording |
| --- | --- |
| `mock_only` | MOCK_ONLY — simulated job report, no native .vi |
| `queued` | QUEUED — accepted by the bridge, waiting for the builder |
| `building` | BUILDING — native builder reported work in progress (Windows only) |
| `completed` | COMPLETED — native builder finished; check the validation level |
| `failed` | FAILED — the build did not complete |
| `cancelled` | CANCELLED — software cancellation only, not an emergency stop |
| `blocked` | BLOCKED — the builder refused the job (fail closed) |

### The MOCK_ONLY rule

`MOCK_ONLY` output is always accompanied by:

> MOCK_ONLY: the bridge simulated a job report only. No .vi file was created,
> no LabVIEW process was started, and nothing was sent to hardware.

and the artifacts list reads `none — no files were produced`. The phrase list
`MOCK_ONLY_FORBIDDEN_CLAIMS` in `states.py` (`.vi file created`, `vi generated`,
`native vi produced`, …) is checked against the rendered window text by
`tests/ui/test_build_states.py`, so a wording regression fails the test suite.

## Validation ladder

`NONE → SPEC_VALID → BUILT → LABVIEW_LOADABLE → RUNNABLE → FUNCTIONALLY_TESTED → HARDWARE_VALIDATED`

- Each rung is rendered as `evidenced / current / not evidenced`.
- A `MOCK_ONLY` result leaves the ladder at `NONE`; it can never mark `BUILT`
  or anything above it.
- `COMPLETED` only marks rungs up to the `validation_level` the builder
  reported — file existence is not evidence.

## Approval gate

1. Prompt submission calls **only** `PlannerPort.plan`.
2. A `valid` plan unlocks the confirmation checkbox.
3. Ticking the checkbox unlocks *Approve and request build*.
4. The build action re-validates: plan exists, plan status is `valid`,
   spec is present, checkbox ticked — otherwise it posts
   *"Build refused: … The builder was not called."*
5. Only then does `BuilderPort.build(spec, approved=True)` run.

There is no code path from prompt submission to the builder.

## Target support statements

| Target | Planning | Native build | Hardware |
| --- | --- | --- | --- |
| `host` (My Computer) | Supported on every platform | Unavailable on Linux; unverified on Windows until Agent B's M0 evidence exists | n/a |
| `myrio_rt` (myRIO RT) | Supported, build-only | Same as above | **Blocked** — no supervised hardware process exists, so motors are never driven from the app |

The capability line in the title bar is generated from the platform:
`UNAVAILABLE on this platform` (non-Windows) or `UNVERIFIED` (Windows, no
builder evidence yet). The UI does not silently switch targets.

## Cancellation semantics

- Cooperative flag checked before and after the blocking port call.
- UI text: *"CANCEL REQUESTED — waiting for the in-flight call to return"* plus
  the standing explanation that cancellation is a **software request only, not
  an emergency stop**, and does not stop, brake or make safe any hardware.
- A cancelled plan never becomes approvable; a cancelled build result is shown
  as `CANCELLED` with the same wording.

## Error presentation

- Errors are shown as text in *Diagnostics / error details*, including the
  exception summary and traceback for planner/builder failures.
- Statuses always contain a literal state word (`BLOCKED`, `FAILED`,
  `MOCK_ONLY`, …) so colour is never the only signal.
- No modal dialog is required to read an error; the transcript also records a
  one-line summary pointing at the diagnostics pane.

## Untrusted input handling

- Prompt text, planner diagnostics and builder output are displayed as data.
- The UI spawns **no processes** and imports **no Windows/NI libraries**
  (enforced by `tests/ui/test_no_windows_imports.py`).
- `looks_like_reference()` flags URLs/paths in text as references, not actions;
  the UI never fetches or executes them.
