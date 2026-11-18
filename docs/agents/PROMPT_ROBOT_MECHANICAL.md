# Agent M — motor mount, CAD and component packaging

Read `AGENTS.md`, `docs/design/PHYSICAL_CAD_AND_PLACEMENT.md`, `design/robot/layout_concept.v1.json`, `docs/design/TEST_MATRIX.md`.

Own only `src/labview_ai/engineering/mechanical/**`, `tests/mechanical/**`, `docs/mechanical/**`. Lead owns shared layout JSON and schemas; propose edits in PR description.

Plan module that receives measured motor geometry, actual wheel/shaft and bracket geometry, chassis channel holes, lift reach and masses; returns fit/clearance/gusset/stability checks with **blocked_missing_evidence** when dimensions are absent. Use candidate Drive CAD STEP 62534 motor mount, 62688 motor and 64423 gusset as *references*, never as proof installed. Include FL/FR/RL/RR labels, positive rotation, hub access, encoder connector, wire sweep, tip margin, arm collision and battery accessibility. Clarify real bracket loads and manufacturer torque data before claiming safety.

First deliverable: CLI/lib for geometry worksheet, exact missing-measurement report and tests (unknown geometry must not be labelled passed). Later: Fusion 360 export guidance and measured assembly BOM; actual final CAD generated only from user-supplied dimensions/authorized reference geometry. No default numeric bracket thickness or 3D-printed load-bearing design recommendation.
