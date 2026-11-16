# ADR-0001 — Local-first architecture

**Status:** Proposed · 2026-11-16

## Context
The team wants free AI assistance with no subscription charges and local data privacy.

## Decision
Use Ollama on the workstation, local document retrieval and local durable file jobs. No cloud model is required in MVP.

## Consequences
Offline runtime after installation. AI quality and latency depend on PC capacity; benchmark candidate coding models before selecting one.
