# Three-agent task board (first two implementation waves)

These are implementation tasks **not yet completed** unless a PR provides evidence.

## Agent A — AI / core

- [ ] A01 Implement strict loader for schema v1 and semantic validator.
- [ ] A02 Validate duplicate IDs, missing endpoints, type mismatch, target mismatch, unknown node and graph limits.
- [ ] A03 Add minimal approved logical node catalog with clearly unverified native mappings.
- [ ] A04 Add deterministic planner stub for Add VI for offline tests; label template-based, not AI.
- [ ] A05 Implement loopback-only Ollama adapter with timeout and bounded JSON retries, no cloud APIs.
- [ ] A06 Add RAG metadata/source interfaces without bundling NI copyrighted contents.
- [ ] A07 Implement PlannerPort; add negative tests and no-model/offline fallback.
- [ ] A08 Provide prompt benchmark fixtures and output provenance.

## Agent B — bridge / native integration

- [ ] B01 Implement safe workspace directory and job ID handling.
- [ ] B02 Implement atomic file-job protocol with duplicate ID protection.
- [ ] B03 Implement mock builder on Linux that returns mock_only, without producing .vi binary.
- [ ] B04 Implement BuilderPort with approvals and dependency gates.
- [ ] B05 Add path traversal, missing dependency, interruption and idempotency tests.
- [ ] B06 Record Windows M0 NI 2019 compatibility checklist and expected evidence.
- [ ] B07 (Windows only) Produce verified BuilderProbe.vi and native .vi proof.
- [ ] B08 (Windows only, after B07) Implement Add VI Builder.vi and native readback.

## Agent C — UI / QA

- [ ] C01 Implement PySide6 application shell, startup/exit and error boundary.
- [ ] C02 Add project/target browser using injected metadata source.
- [ ] C03 Add chat prompt box and plan review showing validation warnings.
- [ ] C04 Require explicit approval before builder call.
- [ ] C05 Add progress/result states including offline, unavailable and MOCK_ONLY.
- [ ] C06 Add Qt worker execution to keep the UI responsive.
- [ ] C07 Add UI smoke tests using fake PlannerPort and BuilderPort.
- [ ] C08 Prepare Windows packaging checklist; do not ship licensed NI content.

## Integration tasks (lead only)

- [ ] L01 Verify shared contracts unmodified and review all three PRs.
- [ ] L02 Merge A, then B, then C with tests after each merge.
- [ ] L03 Test core + fake bridge + UI on Omarchy with internet disconnected.
- [ ] L04 Re-test Python package and GUI on Windows without NI runtime (mock mode).
- [ ] L05 Run native LabVIEW 2019 M0 Windows proof before claiming real VI support.

## Success rule
The goal is not maximum lines of code: it is the first **honestly validated vertical slice** and a reproducible Windows native VI build.