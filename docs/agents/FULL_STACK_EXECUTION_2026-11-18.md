# Full-stack desktop implementation plan

**Goal:** Deliver the offline software tranche in the existing full-robot blueprint, with a usable desktop, real backend integration, persistent sessions/build history, grounded robot answers and installable resources.

**Architecture:** Retain the local Python/PySide6 modular application. SQLite stores local conversation history; durable bridge file jobs store build evidence. Engineering checks are pure software functions. No browser server is required for this workstation application.

**Spec:** `docs/design/START_HERE.md`, `docs/design/TEST_MATRIX.md`, `docs/UX_REDESIGN_V2.md`.

**Authorization:** User requested autonomous development/testing of the complete project and gave implementation discretion. Proceed using the documented architecture and existing three-agent ownership. Parent PRs #6 and #17 are the development baseline, not merged to main by this work.

## Ownership and frozen interfaces

- Lead: packaging/resources, `workspace.py`, `engineering/__init__.py` and `engineering/contracts.py`, root tests, CI, integration and release notes.
- A: core, knowledge, robot catalog/answers, engineering domain subpackages and their tests. This explicitly assigns the proposed specialist lanes to A for this tranche.
- B: bridge, native metadata/documentation, bridge tests.
- C: desktop UI, UI tests, user docs and packaging guides.
- Keep `PlannerPort`, `BuilderPort`, VI schema semantics and job protocol unchanged.
- `EngineeringCheck` follows the sketch in `FULL_STACK_IMPLEMENTATION_AGENTS.md`. Its `pass` means a software check only.
- `resources.load_json(name)` loads allowlisted canonical schema/example/layout resources in source and installed packages.
- `SessionStore(path)` exposes `create_session(title)`, `list_sessions(limit=50)`, `append_message(id, role, text)` and `messages(id)`. History never restores approval or executes content.
- `BridgeBuilder.history(limit=100)` exposes persisted job evidence. Queued cancellation is software-only.

## Execution checklist

- [x] Inspect original checkout, GitHub PRs, design docs and connected Drive references; preserve existing worktrees.
- [x] Reproduce baseline failures: original main has 8 Windows failures; blueprint catalog contains an invalid state.
- [ ] Add failing persistence/resource tests, implement bounded local SQLite sessions and resource packaging.
- [ ] A: fix catalog loading; exercise K01–K16 with grounded routing, part lookup, permission-aware metadata and engineering checks.
- [ ] B: fix platform tests, add read-only build history/cancellation, prove lease ownership before publication.
- [ ] C: fix approval invalidation and production fallback behavior; implement workspace tabs, theme, settings, history and source/placement views.
- [ ] Integrate reviewed commits on isolated branch. Run full pytest, Ruff, compileall, doctor and desktop smoke.
- [ ] Build wheel and sdist; install from wheel outside repository; exercise real plan -> approved mock artifact and robot queries.
- [ ] Visually inspect desktop at 1280x720, 1440x900, 1920x1080. Record limitations.
- [ ] Review secrets/private-file exclusions, publish branch and review PR without merging main.

## Review focus

1. Edited prompts/targets and failed planner runs must invalidate approval.
2. Installed packages must not depend on a developer checkout or silently use demo ports.
3. Corrupt/partial jobs and lost leases must not become successful builds.
4. Unknown measurements, board counts, calibration and source permissions must remain unknown.
5. History must remain inert text, survive restart, reject malformed input and never carry approval.

## Evidence boundaries

Software completion does not establish native VI or hardware completion. A LabVIEW executable exists locally, but license, scripting operations and native M0 are not proven. Native runner remains disabled; physical measurements and supervised gates remain separate requirements. Older Drive setup material targets 2018 and is not used as proof for the 2019 installation.
