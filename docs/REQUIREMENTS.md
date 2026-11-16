# Requirements specification (SRS v1)

**Status:** Design proposal — no functioning AI-to-VI generator is claimed.

## User roles
Student developer (prompts, design review), LabVIEW integrator (VI scripting and dependencies), robot/QA tester (hardware profile, verification), supervisor (evidence and sign-off).

## Functional requirements

| ID | Priority | Requirement | Acceptance criterion |
|---|---|---|---|
| FR-01 | MVP | Enter a natural-language prompt and select a target | Recorded prompt and target |
| FR-02 | MVP | Use local Ollama inference | End-to-end flow offline after installation |
| FR-03 | MVP | Retrieve permitted local NI/Studica reference knowledge | Response with provenance |
| FR-04 | MVP | Convert prompt to versioned structured VI specification | JSON Schema and semantic tests pass |
| FR-05 | MVP | Restrict all node usage to verified node registry | Unknown node rejected before LabVIEW |
| FR-06 | MVP | Generate an actual editable VI (front panel + block diagram) | LabVIEW 2019 opens and inspects it |
| FR-07 | MVP | Preserve original VIs/projects | SHA-256 unchanged; output in staging |
| FR-08 | MVP | Detect unsupported functions, target mismatches, missing packages | Precise error category returned |
| FR-09 | MVP | Require human approval of AI plan before build | Local approval audit record |
| FR-10 | MVP | Maintain generation history and results | Job ID, spec, status, builder version stored |
| FR-11 | MVP | Generate host arithmetic, Boolean functions and simple structures | Native and functional tests |
| FR-12 | MVP | Inspect available project/VI dependencies | Dependency list from native LabVIEW, not guesswork |
| FR-13 | Later | Safely modify copies of existing VIs | Diff/review and reversible changes |
| FR-14 | Later | Diagnose broken arrows and connection errors | Native evidence attached |
| FR-15 | Later | Generate myRIO Real-Time target VIs | Version, hardware profile and target checked |
| FR-16 | Later | Use tested Studica motor/sensor subVIs | Verified connector signatures and safety approval |
| FR-17 | MVP | Provide cancellable, idempotent build jobs | No duplicate artifacts or silently corrupted files |

## Nonfunctional requirements

- **Offline and private:** No cloud model API, hidden telemetry or internet dependency at runtime.
- **Zero additional subscription cost:** Requires existing legitimately licensed LabVIEW 2019.
- **Fail closed:** Reject unverified nodes, paths, types, targets, unsafe motor actions.
- **Reproducible:** Save spec hash, builder version, registry revision and template hashes.
- **Deterministic generation:** The native builder's output graph is specified by validated inputs.
- **Responsive UI:** Inference/build tasks do not block main GUI thread.
- **No automatic deployment:** Building code and energizing hardware are separate acts.
- **Auditability:** Record successful and unsuccessful jobs, diagnostics and evidence.

## Deferred scope

Do not promise arbitrary third-party palettes, automatic FPGA recompilation, perfect Nigel parity, model fine-tuning, direct proprietary VI binary generation from Python, or robot autopilot deployment.

## Verification levels

SPEC_VALID → BUILT → LABVIEW_LOADABLE → RUNNABLE → FUNCTIONALLY_TESTED → HARDWARE_VALIDATED (only if appropriate). Each stage needs its own evidence; earlier stages never imply later ones.
