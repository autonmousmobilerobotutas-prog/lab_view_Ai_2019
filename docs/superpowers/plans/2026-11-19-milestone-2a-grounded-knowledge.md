# Milestone 2A Grounded Knowledge Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a deterministic, evidence-aware Studica kit assistant that passes K01–K16 without inventing physical facts.

**Architecture:** Extend the existing catalog with backwards-compatible identity metadata, add a separately validated packaged claim registry, and compose scenario-aware answers through the existing `answer_question()` boundary. The UI remains unchanged and consumes the original fields plus optional structured detail.

**Tech Stack:** Python 3.12, packaged JSON resources, dataclasses, pytest, Ruff.

**Spec:** `docs/superpowers/specs/2026-11-19-milestone-2a-grounded-knowledge-design.md`

## Global Constraints

- Runtime is offline and read-only; no network, Drive sync, shell, model, or hardware access.
- Preserve Milestone 1 UI, session, approval, CLI, and mock-only VI behavior.
- Never commit proprietary manual/CAD bodies, credentials, test artifacts, or generated VIs.
- Candidate values require exact-model conditions; no answer promotes a hardware test.
- Do not implement Milestones 2B/2C or physical myRIO testing.

## Review Focus

- A new/unknown motor label must suppress candidate 62688 geometry and request revalidation.
- Alias collisions must resolve deterministically without silently selecting an unrelated part.
- Source/claim dangling references or unsupported evidence levels must fail catalog loading.
- Electrical wording must distinguish documented logical mappings from approved physical wiring.
- Empty, oversized, or adversarial questions must remain bounded and cannot authorize actions.

---

### Task 1: Backwards-compatible kit identity metadata

**Files:**
- Modify: `src/labview_ai/robot/kit_inventory.json`
- Modify: `src/labview_ai/robot/catalog.py`
- Test: `tests/robot/test_kit_catalog.py`

**Interfaces:**
- Produces: validated optional `aliases: list[str]` and `part_numbers: list[{value, status}]` on component records.

- [ ] Add failing tests for candidate part numbers, alias search, v1 custom catalogs, duplicate aliases, and malformed part-number records.
- [ ] Run `pytest tests/robot/test_kit_catalog.py -q` and confirm the new tests fail for missing validation/data.
- [ ] Add the minimum validator/search behavior and curated component identity records.
- [ ] Re-run the targeted tests and commit the green slice.

### Task 2: Approved local claim registry and retrieval

**Files:**
- Create: `src/labview_ai/robot/knowledge_claims.json`
- Create: `src/labview_ai/robot/knowledge.py`
- Modify: `src/labview_ai/robot/__init__.py`
- Test: `tests/robot/test_knowledge_retrieval.py`

**Interfaces:**
- Produces: `load_knowledge() -> dict`, `validate_knowledge(doc, catalog) -> dict`, and `retrieve_claims(query, *, catalog, knowledge, limit=12) -> tuple[dict, ...]`.

- [ ] Add failing behavioral tests for exact part-number retrieval, alias retrieval, source scoping, conditional specifications, bounded input, and dangling/unsafe claims.
- [ ] Run the new test module and verify expected failures.
- [ ] Implement validation/retrieval and curated claims for motors, mounts/braces, chassis, myRIO, MD2, power, sensors, camera, and lift/gripper.
- [ ] Re-run retrieval and existing robot tests, then commit the green slice.

### Task 3: K01–K16 proactive answer policies

**Files:**
- Modify: `src/labview_ai/robot/assistant.py`
- Modify: `src/labview_ai/robot/__init__.py`
- Test: `tests/robot/test_acceptance_k01_k16.py`
- Test: `tests/robot/test_assistant.py`

**Interfaces:**
- Extends: `GroundedAnswer` with tuple fields `applications`, `compatibility`, `risks`, `unknowns`, `verification_steps`, and `evidence_ids` while preserving existing fields.
- Consumes: `retrieve_claims()` and existing catalog status/search functions.

- [ ] Add one failing behavioral acceptance test for each K01–K16 plus adversarial/unknown-label mutations.
- [ ] Run the acceptance module and confirm failures are caused by missing scenario behavior.
- [ ] Implement the minimal deterministic classifier/composer with safe refusals and source-scoped conditional facts.
- [ ] Run acceptance, assistant, knowledge, and catalog tests until green; refactor duplicated composition only after green.
- [ ] Commit the completed knowledge behavior.

### Task 4: Documentation and integration verification

**Files:**
- Modify: `knowledge/robot/README.md`
- Create: `docs/agents/HANDOFF_MILESTONE2A_2026-11-19.md`

**Interfaces:**
- Documents the offline claim boundary, K01–K16 evidence, limitations, and next milestone without claiming hardware validation.

- [ ] Run targeted robot/knowledge tests and representative CLI questions.
- [ ] Run the full suite once, then Ruff, compileall, doctor, and `git diff --check`.
- [ ] Audit changed paths and repository diff for secrets, proprietary bodies, generated binaries, UI/packaging changes, and out-of-scope work.
- [ ] Write the handoff with actual command outputs, commit, push the dedicated branch, and open a PR without merging.
