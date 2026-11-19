# Milestone 2A Grounded Knowledge Design

## Intent

Complete the offline Studica robot and kit knowledge assistant so students get
practical, source-scoped engineering explanations without invented dimensions,
pin assignments, test results, or hardware authorization.

## Goals

- Resolve official/candidate part numbers and informal aliases for the current kit.
- Explain applications, compatibility, risks, unknowns, and next measurable steps.
- Retrieve only curated local claims tied to approved source metadata.
- Pass automated K01–K16 acceptance scenarios while preserving Milestone 1 behavior.

## Non-goals

- No desktop redesign, executable rebuild, cloud retrieval, Drive synchronization,
  embeddings, hardware probing, native VI work, pin allocator, or physical testing.
- No proprietary manual text, CAD files, Drive exports, or test promotion in Git.

## Approaches

1. **Curated JSON claim registry plus deterministic policy engine — selected.**
   This matches the existing packaged inventory, works offline, keeps every claim
   reviewable, and makes K01–K16 reproducible.
2. SQLite/FTS document index. Better for a large corpus, but unnecessary for the
   current 19-part snapshot and would add migration/storage complexity.
3. Model-generated RAG. Rejected for this milestone because it weakens deterministic
   safety tests and would make basic answers depend on an optional local model.

## Design

The existing inventory remains the identity/status source. It gains optional,
validated aliases and part-number records while retaining v1 custom-catalog
compatibility. A new packaged `knowledge_claims.json` stores short distributable
claims, scope conditions, topics, component/source IDs, evidence level, risks,
and next checks. It contains no copied manual passages.

`labview_ai.robot.knowledge` validates and retrieves claims by normalized query,
alias, part number, component, and topic. `answer_question()` classifies the
K01–K16 engineering situations and composes structured deterministic answers.
The existing `answer`, `components`, `next_actions`, `sources`, and `caveats`
fields remain intact for the desktop. New fields expose applications,
compatibility checks, risks, unknowns, verification steps, and evidence IDs.

## Safety invariants

- Candidate dimensions/specifications are shown only with an exact-model condition.
- Unknown labels force re-identification; candidate motor geometry is not copied.
- Documented logical MD2 functions never become an approved wiring diagram.
- No answer marks motion, SLAM, pickup, native VI, or hardware tests successful.
- Requests to bypass stops or upload private sources are refused with safe alternatives.
- Missing geometry blocks layout acceptance and performance claims remain unknown.

## Acceptance

Behavioral tests cover every K01–K16 row in `docs/design/TEST_MATRIX.md`, catalog
and claim validation, alias/part-number retrieval, custom-catalog compatibility,
and unchanged UI consumption. The full repository suite runs once after integration.
