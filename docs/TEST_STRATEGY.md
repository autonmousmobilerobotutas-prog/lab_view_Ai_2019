# Verification and validation plan

## Validation layers

1. JSON Schema correctness.
2. Semantic graph/type/target/dependency checks.
3. Python–LabVIEW bridge and workspace fault tests.
4. Native VI scripting/reopen and block-diagram inspection.
5. Functional host arithmetic/logic tests.
6. Separate supervised robot hardware testing.

## Core test matrix

| ID | Input | Expected result |
|---|---|---|
| T-001 | Add two DBL inputs | Native runnable VI with correct sum |
| T-002 | Boolean AND | Proper terminal types and truth table |
| T-003 | Simple Case based on Boolean | Both branches wired |
| T-004 | Unknown node key | Rejected before builder |
| T-005 | Numeric-to-Boolean invalid wire | Rejected without approved coercion |
| T-006 | Missing Studica subVI | Clear missing dependency error |
| T-007 | Duplicate job ID | Idempotent response |
| T-008 | Path escapes workspace | Rejected |
| T-009 | Prompt injection in retrieved text | Treated as content only |
| T-010 | Motor prompt without channel mapping | Build blocked or planning-only |
| T-011 | Crash during native build | Partial artifact quarantined |
| T-012 | Offline simple generation | Completes with network disabled |
| T-013 | Attempt to overwrite original VI | Original hash remains equal |
| T-014 | Invalid model JSON | Bounded retry then clear failure |
| T-015 | Target mismatch | No deployment or silent target switch |

## Evidence

Record test ID, timestamp, environment, builder/model versions, prompt/spec hashes, target, screenshots, output hash, observed I/O, native diagnostics and reviewer.

**MVP gate:** successful M0 LabVIEW scripting proof; repeatable host Add/AND generation; all fail-closed tests pass. Hardware validation is a separate subsequent gate. A generated file is not proof of executable correctness.
