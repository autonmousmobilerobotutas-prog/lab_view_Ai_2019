# ADR-0005 — Keep private binary dependencies outside Git

**Status:** Proposed · 2026-11-16

## Context
Drive resources include copyrighted NI/Studica manuals, toolkits and LabVIEW binaries.

## Decision
Maintain a private GitHub repository for original documentation, schemas and future team-authored code. Link to references; do not redistribute dependencies without rights.

## Consequences
Developers need legitimate local access to LabVIEW and Studica dependencies; repository is intentionally not self-contained for native hardware code.
