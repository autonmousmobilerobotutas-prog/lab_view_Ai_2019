# Agent U — complete kit assistant UI and proactive answers

Read `AGENTS.md`, `docs/design/ASSISTANT_BEHAVIOR_AND_UX.md`, `docs/agents/FULL_STACK_IMPLEMENTATION_AGENTS.md`, `docs/design/TEST_MATRIX.md`.

Own only `src/labview_ai/ui/**`, `tests/ui/**`. Preserve existing approval flow and MOCK_ONLY builder status. Extend the current "Robot kit" viewer and "Ask robot" action into a multi-domain project dashboard: component explorer with evidence, concept/measurement layout, motor-mount fit prompts, electrical pin-conflict warnings, navigation readiness, test register and report/logbook status. Existing chat should route questions **without confusing explanation with building VIs**; no new deployment or hardware buttons.

First acceptance: "Where do I put four motors and braces?" shows grounded motor-mount/CAD reference, uncertainty and next measurement; "Where should battery/myRIO/MD2 go?" shows placement tradeoffs and constraints; "Can one MD2 drive four motors?" flags missing verified channel count. Run headless Qt tests and verify no build port was called by a robot knowledge question. No direct Drive export or cloud model requirement. Document accessibility, screenshots and honest status labels.
