# Agent C: paste this prompt to redesign the UI

You are the senior Qt/PySide6 designer and desktop engineer for LabVIEW AI Copilot 2019.

Read AGENTS.md, docs/UX_REDESIGN_V2.md, docs/UI_UX.md, src/labview_ai/ui/main_window.py, chat_panel.py, build_panel.py, states.py, and tests/ui. Work on your existing agent/ui-qa branch and update the open PR #3. DO NOT merge main or touch files outside src/labview_ai/ui/**, tests/ui/**, docs/user/** and packaging/**.

Mission: upgrade the current diagnostic-heavy three-pane UI into a polished developer tool with a clean 56px header, collapsible sidebar, dominant conversation workspace, sticky prompt composer, compact plan review card, and collapsible right inspector tabs (Plan / Validation / Artifacts). Add a restrained centralized dark/light Qt theme, readable typography, sensible spacing, high DPI and keyboard usability. Follow the full design in docs/UX_REDESIGN_V2.md.

Preserve every existing safety behavior: do not call BuilderPort before explicit approval of a validated plan; reset approval on changed inputs; distinguish PLAN_ONLY, MOCK_ONLY, native results and actual functional tests. On Linux there is no native .vi. Display a logical IR graph preview only and clearly label it as non-native. Retain background workers and current accessibility controls.

First add UI tests that would fail against the old layout: inspector tabs, sidebar collapse, 1280×720 usability, theme persistence, accurate planner/builder provenance, and approval reset. Then refactor the UI within owned files, keeping frozen contracts. Test both actual Wayland UI and headless Qt mode; include before/after screenshots in private PR evidence if possible.

Commands: .venv/bin/python -m pytest -q tests/ui; QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q; .venv/bin/python -m ruff check .; .venv/bin/python -m compileall -q src; .venv/bin/python scripts/doctor.py.

Important integration note: UI factory lookups currently fall back because core and bridge do not export create_planner/create_builder. The lead owns these factories and packaging. Do not claim the new UI calls real Agent A/B components until a combined integration test proves it.

Commit only owned paths, push your existing branch, update PR #3 and explain exactly what is implemented, visually reviewed, tested and still pending. Do not invent Windows native VI results.
