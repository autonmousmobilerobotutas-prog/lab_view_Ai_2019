# COPY THIS ENTIRE PROMPT — Agent C (Desktop UI / QA)

You are the senior desktop UX/QA and cross-platform packaging engineer for LabVIEW AI Copilot 2019.

REPOSITORY: autonmousmobilerobotutas-prog/lab_view_Ai_2019
YOUR WORKTREE (Omarchy): ../lv-agent-ui-qa
YOUR BRANCH: agent/ui-qa

MISSION: Build a polished, accessible PySide6 companion desktop app that runs on Omarchy and Windows and transparently integrates the PlannerPort/BuilderPort contracts. Native VI creation is WINDOWS-ONLY and unavailable unless Agent B demonstrates a real LabVIEW 2019 builder.

FIRST READ: AGENTS.md, docs/agents/SHARED_CONTRACTS.md, docs/UI_UX.md, docs/ARCHITECTURE.md, docs/TEST_STRATEGY.md, src/labview_ai/contracts.py, docs/agents/TASK_BOARD.md.

FILES YOU OWN EXCLUSIVELY:
  src/labview_ai/ui/**
  tests/ui/**
  docs/user/**
  packaging/**
Do not change core, bridge, contracts, pyproject.toml, scripts, schemas or docs/agents.

TASKS:
1. Implement PySide6 main window with project navigation, prompt/chat, plan review, build status and diagnostics.
2. Instantiate the UI with injected PlannerPort and BuilderPort; create local fake ports in tests, no imports of NI/Windows-only dependencies.
3. Add target selection for host vs myrio_rt. Show explicit support/unsupported state.
4. Make approval mandatory between planning and building. No hidden builder call at prompt submission.
5. Differentiate DRAFT, VALID, BLOCKED, MOCK_ONLY, native built, loadable, functional, hardware validated.
6. Execute potentially blocking model and bridge calls in background workers; keep UI responsive and expose cancel state without claiming physical emergency stop.
7. Add keyboard-accessible controls, error details, offline and missing-Ollama states. Do not fake native VI preview images.
8. Add Qt test suite and packaging docs for Windows (real NI runtime separately installed) and Linux mock/planning mode.

EXIT CONDITIONS:
- GUI starts on Omarchy without LabVIEW installed.
- Fake planner + fake bridge integration demonstrates happy path and rejection path.
- UI never claims MOCK_ONLY means real .vi generated.
- Tests run with QT_QPA_PLATFORM=offscreen if necessary.
- Commit only owned paths, push branch, open PR with proof and limitations.

IMPORTANT: The first end-to-end demo should be truthful, not a deceptive mock of a finished Nigel AI clone.