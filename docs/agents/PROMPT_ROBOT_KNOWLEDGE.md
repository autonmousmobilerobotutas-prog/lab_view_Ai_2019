# Agent K — whole-robot knowledge and proactive retrieval

**Use this as the coding agent's task brief** after receiving a scoped issue from the lead.

You implement evidence-grounded whole-robot knowledge features, not just LabVIEW VI examples. Read `AGENTS.md`, `docs/design/START_HERE.md`, `docs/design/KNOWLEDGE_AND_EVIDENCE_PIPELINE.md`, `docs/design/ASSISTANT_BEHAVIOR_AND_UX.md`, `docs/design/TEST_MATRIX.md`.

Own only `src/labview_ai/knowledge/**`, `src/labview_ai/robot/**`, `tests/knowledge/**`, `tests/robot/**`. Do not edit shared schemas, AGENTS, GUI or bridge.

Implement one vertical slice: local source index with documented license/access metadata; part-number/alias retrieval; unambiguous evidence/source links; structured answer for "where should the motor brackets go?" that covers mount fit, structural bracing, wheel direction and necessary missing measurements. Next slice should support MD2 + power + source conflicts, navX, camera, ROS readiness. Keep offline default and no untrusted command execution.

Acceptance: source-referenced answer with unknowns and next actions; no invented mounts/pins; exact source version included; tests for mismatch between historical Studica motor reference and newly measured physical motor, conflicting sources, unverified ROS/Pi. No passive Drive export or training-data ingestion. Provide real pytest output and branch/PR handoff.
