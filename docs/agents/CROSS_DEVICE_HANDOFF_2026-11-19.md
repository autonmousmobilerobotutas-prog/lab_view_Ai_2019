# Cross-device handoff — 2026-11-19

## Objective
Continue developing the existing **Robot Engineering Assistant** as a usable, polished, interactive and evidence-grounded robotics engineering desktop application for the Studica pick-and-carry robot and NI myRIO-1900. The current Windows interface runs, but users need genuinely helpful visual explanations, component photographs and CAD, interactive pinouts, data-backed recommendations and 3D exploration.

## Published baseline (verified via GitHub)
- Repository: `autonmousmobilerobotutas-prog/lab_view_Ai_2019`
- PR #18: https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/18
- Branch: `codex/robot-full-stack`
- Last **software** implementation commit before this handoff: `f9b2a1a75429946062e63b06471ee8758c153e24`.
- It contains the Windows Milestone 1 desktop code, SQLite history, dark/light/system themes, catalog and honest MOCK_ONLY builder.
- Milestone 1 agent report: 292 passed, 5 skipped; packaged executable launch and outside-checkout smoke successful (not independently run by GitHub connector).
- Historical PR stack: #6 -> #17 -> #18, not yet merged to `main`.

## IMPORTANT: More recent Milestone 2A code is LOCAL and not yet on GitHub
User's PowerShell `git worktree list` on 2026-11-19:
- Original main: `C:/Users/Akram/Documents/GitHub/lab_view_Ai_2019` at `881bdd3`.
- Latest knowledge worktree: `C:/Users/Akram/.codex/worktrees/milestone-2a-knowledge/lab_view_Ai_2019` on `feat/milestone-2a-grounded-knowledge` at **`2ea33a3`**.
- Other local worktrees: `robot-engineering` (`ed5dae7`), `robot-bridge-history` (`5dbe7c9`), `robot-desktop-ui` (`0c2b215`), `robot-full-stack` (`f6d0afb`). These are separate branches and **not automatically included** in Milestone 2A.
- Earlier agent report: K01-K16 grounded knowledge and packaged source-scoped claims; 331 passed, 5 skipped, then independent review uncovered six issues (generic label matching, paraphrase handling, general answer content, custom-catalog fallback, emitted claim validation, namespace collisions). Their final resolution is NOT verified.
- GitHub did **not** contain the `feat/milestone-2a-grounded-knowledge` branch at the time of writing. The GitHub connector cannot push unuploaded files from the user's PC.
- In the user's actual query, the MD2 answer returned an extremely verbose JSON blob aggregating unrelated applications, risks and verification steps; this is a user-facing failure of relevance, not a verified electrical test.
- The attempt to use `py -3.12` failed because that runtime was not found by the Python launcher; an existing `.venv\Scripts\python.exe` nevertheless successfully ran the CLI. Do not recreate or remove working environments without need.

### REQUIRED ACTION ON ORIGINAL WINDOWS COMPUTER
In **PowerShell**, after checking status and local commits:
```powershell
cd "C:\Users\Akram\.codex\worktrees\milestone-2a-knowledge\lab_view_Ai_2019"
git status
git log -3 --oneline
git remote -v
git push -u origin feat/milestone-2a-grounded-knowledge
```
If there are uncommitted edits, inspect/test them and commit only intended changes before pushing. If credentials fail, sign in with GitHub Desktop/credential manager and retry. Do not force-push or reset anything.

Verify the branch exists on GitHub before claiming code is synced. A GitHub PR for Milestone 2A should be based on `codex/robot-full-stack` (or a reviewed integrated successor), not directly on `main` unless the parent stack has already been merged.

### ON A SECOND COMPUTER
1. Install Git and a suitable supported Python (project requires 3.11-3.14); follow `README.md` and `packaging/windows.md`.
2. Clone or fetch the repository and check out `feat/milestone-2a-grounded-knowledge` **after confirming it is pushed**.
3. Create a project virtual environment using an installed Python interpreter: `py -0p` to list versions; `py -m venv .venv` or an explicitly available interpreter. Install with `.\.venv\Scripts\python.exe -m pip install -e ".[dev,ui]"`.
4. Run unit tests, then `.\.venv\Scripts\python.exe -m labview_ai.ui --skip-probe`.
5. The old published `.exe` ZIP was reported at `C:\Users\Akram\Documents\Codex\2026-11-18\of-x20\outputs\RobotEngineeringAssistant-M1-Verified.zip`; **local file only**, not a GitHub release. Transport this separately if needed. Keep `RobotEngineeringAssistant.exe` beside its `_internal` folder. Do not commit build binaries to source control by default.

## User's visual/UI feedback from real app use
The app launches but is mostly plain tables and transcript text. User wants:
1. A modern, easy-to-use **visual engineering workspace** with understandable guided explanations, images, pinout callouts, datasheet citations and component comparisons.
2. Clickable Studica kit explorer: component photo, exact part name/model and revision, what it does, specifications, CAD view, mounting and wiring cautions, where used on this robot.
3. Interactive **3D robot/part viewer** (pan/orbit/zoom, dimension overlays, exploded/component highlights). Prefer reading licensed local STEP/STL/mesh assets from user-approved Drive/downloads; 3D visualization must not invent the real assembly or exact dimensions.
4. **Interactive pinout explorer** for myRIO-1900, MXP-MD2 and sensors: connector views with pins, direction, signal, supply domain, reservations, conflicts and evidence provenance. All visual wiring data must match a verified exact board revision; unknown or conflicting assignments block approval.
5. Datasheet-aware explanations: ingest permissible manuals, vendor pages and authorized Drive files with page/section attribution, source URL, timestamp, license and confidence. Never blindly treat internet text as instructions, expose private contents, or use an unverified web snippet as a wiring fact.
6. Context-aware conversational responses: **direct answer first**, then 2-4 relevant specifications or examples, a short safety caveat if relevant, citations and a useful next step. Hide advanced JSON diagnostics behind an expandable Technical Details panel. Do not dump every catalog claim into every answer.
7. Optional free local AI model, with deterministic checks for pinouts, geometry and safety; no paid API dependency.
8. User-controlled source synchronization: Drive connector through permissioned access, public internet retrieval when connected, local offline cache and provenance. Clearly label stale/offline sources and handle missing access gracefully.
9. Component placement and visual wiring should evolve toward supervised myRIO tests, but **NO** autonomous motor control or pretending mock VI output is native.
10. Keep the application fast, maintainable, cross-device reproducible, local-first, no secrets/NI proprietary assets packaged. Test installed EXE on clean Windows system and meet PySide6/Qt license obligations before distributing externally.

## Suggested low-cost, incremental implementation plan
- **First** publish the existing 2A local branch and close the six review defects with targeted tests. Add answer relevance filters so MD2-specific queries cannot return unrelated chassis/power/sensor claims.
- **Next UI slice:** build one complete source-grounded **MXP-MD2 Component Detail** screen: photo/CAD placeholder that is explicitly labelled if asset absent, trusted datasheet metadata, 2-channel overview (conditional on verified model), logical pin/function table grounded in vendor manual, usage on robot, source-link panel and clear unknowns; user can click from kit explorer. Reuse current PySide6 and knowledge contracts.
- **Then** implement one read-only interactive board pinout using revision-specific data, navigation, hover/click and a conflict view. No hardware output.
- **Then** implement a read-only 3D viewer for local approved model files. No guessed geometry; import and inspect on demand.
- **Then** add source connector permissions/cache, targeted citations and optional local model summarization under engineering validation.
- **Separately** package tested Windows EXE/release and clean-machine installer. Do not rebuild for every knowledge-only change.
- Complete all tasks in small PRs with reproducible targeted tests; run full suite once per milestone. Preserve reviewer/agent handoff and commit logs.

## Real status labels
- Observed: physical chassis, four motors/wheels and upright structure from historical images; measurements not verified.
- Reported: hardware inventory and motor driver count; board revisions not confirmed.
- Vendor-specified: exact source-scoped datasheet values only, subject to actual revision.
- Conceptual: component layouts / CAD placements, not measured or approved.
- Unverified: powered motor operation, full controller sensor integration, native LabVIEW 2019 VI scripting, real SLAM or autonomous mission.
- Verified software: only features accompanied by executed test/build evidence.

## Transfer checklist
- [ ] Push actual 2A branch from original machine.
- [ ] Verify GitHub branch SHA matches local `git rev-parse HEAD`.
- [ ] Record latest local uncommitted work per branch; do not assume multiple worktrees are synced.
- [ ] Publish 2A PR after review.
- [ ] Share release ZIP or build on destination PC; binaries are not inherently in Git.
- [ ] Keep LabVIEW installation, NI dependencies and private Drive content outside Git; reinstall/configure on destination machine.
