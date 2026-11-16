# ADR-0003 — LabVIEW-native VI Scripting builder

**Status:** Proposed; pending native M0 test · 2026-11-16

## Context
Directly writing proprietary .vi binaries in Python is fragile, and project VIs must remain editable in LabVIEW 2019.

## Decision
Python owns AI/UI/JSON validation. A native LabVIEW Builder.vi creates and checks VI objects via VI Scripting.

## Consequences
Requires installed LabVIEW and actual availability of version-specific methods. FPGA and all external palette classes are not assumed supported.
