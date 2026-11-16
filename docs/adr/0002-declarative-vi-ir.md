# ADR-0002 — Declarative VI specification

**Status:** Proposed · 2026-11-16

## Context
Model-generated commands are unsafe and LabVIEW nodes have proprietary native structure.

## Decision
Define versioned JSON IR, a strict node registry, graph validation and a trusted native builder. Unregistered functions cannot be generated.

## Consequences
Controlled, traceable and testable generation; many LabVIEW operations remain unsupported until explicitly mapped and verified.
