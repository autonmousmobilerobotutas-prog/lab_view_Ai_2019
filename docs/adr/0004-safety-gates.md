# ADR-0004 — Build-only policy for robot control

**Status:** Proposed · 2026-11-16

## Context
Incorrect AI-generated motor output can cause real movement and damage.

## Decision
No automatic build-and-run, physical deployment or FPGA flashing. Require validated hardware profiles, explicit review and supervised physical tests.

## Consequences
More deliberate workflow. Native VI validity is distinct from correct control logic and safe hardware behavior.
