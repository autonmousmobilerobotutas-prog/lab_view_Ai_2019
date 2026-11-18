# Integration and verification plan — Agents A, B and C

**Status:** Originally a plan; updated with the 2026-11-18 **upgrade branch** integration change (tests not executed here).
**GitHub:** PRs #1–#4 were merged into `main` on 2026-11-17. The upgrade branch supplies `labview_ai.core.create_planner()` and `labview_ai.bridge.create_builder()` factories required by `ui.ports.load_ports()`. Native VI generation remains blocked and default backend is explicitly mock.

## Historical integration blocker — addressed in upgrade branch

Agent C src/labview_ai/ui/ports.py searches for factory functions:
- labview_ai.core.create_planner()
- labview_ai.bridge.create_builder()

The merged main code lacked these factories before the upgrade. In the upgrade branch, they now return `OfflinePlanner` and `BridgeBuilder(backend='mock')` using an OS user-data workspace. New integration tests assert these types, approval and mock-only status; they still require test execution on a configured machine.

## Lead-owned integration work

1. Implement a reviewed composition root / factories without changing the frozen PlannerPort and BuilderPort.
2. Default on Linux to Agent A OfflinePlanner and Agent B BridgeBuilder with backend mock; label real selected implementations.
3. Configure OllamaPlanner only by explicit user selection and an installed local model.
4. Use a stable platformdirs user data workspace; do not write inside package installation folders.
5. Package schema and canonical fixture as read-only resources for editable source and installed wheel. Avoid two drifting schemas or registries.
6. Resolve pre-existing JSON Schema metaschema identifier warning.
7. For native mode only: resolve lease token check/replace race and verify ownership before publishing native success.
8. Keep all NI hardware control blocked until Windows LabVIEW 2019 M0 proof.

## Command-line verification on Agent C worktree

    cd /home/aksm/Projects/lab_view_Ai_2019-main1/lab_view_Ai_2019-main/lv-agent-ui-qa
    .venv/bin/python -m pytest -q tests/ui
    QT_QPA_PLATFORM=offscreen .venv/bin/python -m labview_ai.ui --smoke
    .venv/bin/python -m labview_ai.ui --skip-probe

The UI PR reports 54 UI tests passed and 56 total tests in its isolated branch. These results do not establish A+B+C integration.

## Manual smoke scenario on Linux

- Open the UI using the command above and choose My Computer / host.
- Enter the prompt: Create Add VI.
- Click Plan, inspect the plan outline and confirm that it is labeled VALID.
- Confirm that no builder is called until explicit approval.
- Approve and request build.
- Confirm visible result MOCK_ONLY, validation NONE, and no native .vi file.
- Enter an unsupported prompt such as Control four motors on myRIO. It must be BLOCKED.
- Reopen the app, check UI responsiveness and status clarity.

## Combined integration tests (after lead integrates PRs)

Run in a new clean integration branch, not on main:

    QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
    .venv/bin/python -m ruff check .
    .venv/bin/python -m compileall -q src
    QT_QPA_PLATFORM=offscreen .venv/bin/python -m labview_ai.ui --smoke
    .venv/bin/python scripts/doctor.py

Test exact integration class identities: UI must use Agent A OfflinePlanner and Agent B BridgeBuilder; not the built-in demo fallbacks. Check real mock job/result files and idempotency. Reinstall package in a fresh venv and run from an unrelated working directory. Perform an offline test with public network unavailable.

## Evidence levels

| Level | Valid claim | Evidence |
| --- | --- | --- |
| L0 | Python tests pass | Executed pytest/Ruff/compileall |
| L1 | Desktop opens | Smoke + human visual check |
| L2 | Logical planning | Real PlannerPort returns validated spec |
| L3 | Mock integration | Real BridgeBuilder writes honest mock report |
| L4 | Native build | Windows LabVIEW 2019 generates editable .vi |
| L5 | Functional VI | Reopen VI and run numerical test |
| L6 | Robot hardware | Separately supervised physical verification |

Do not present L0–L3 as evidence for L4–L6.

## Merge order

Review A → B (mock-only) → C; merge each only after checks and peer review. Keep lead-owned factories/resource packaging in a separate integration PR. UI redesign follows Agent C PR #3 review and does not expand hardware permission.
