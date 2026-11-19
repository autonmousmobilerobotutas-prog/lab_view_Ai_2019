# Interactive workspace handoff

Feature #19 is on `feat/interactive-engineering-workspace`, stacked on
Milestone 2A PR #23. Use **Overview** for subsystem status and recent sessions
and **Components** for searchable cards, detailed evidence, links, comparison,
and component-aware questions. The Assistant tab stays active at startup to
preserve the existing planning workflow and keyboard shortcuts.

The workspace inherits the existing light and dark settings. The GUI suite
checks panel sizes at 1280×720, 1440×900, and 1920×1080 in both themes using
Qt's offscreen platform. Full pytest returned 353 passed and 5 existing Windows
symlink skips. Ruff, compileall, and the diff check passed.

The explorer labels unavailable pictures, pinouts, and models. Source links
open only when selected. The current device status is unverified because the
workspace has no live telemetry. Technical Details shows the latest structured
answer, while conversation text continues to use the existing local store.

Next phase is issue #20. Add source- and revision-scoped read-only pinout
records and MD2 conflict checks, then connect the viewer to the component
explorer. The executable rebuild follows the pinout and CAD phases.
