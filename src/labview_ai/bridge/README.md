# Approved-job bridge (Python side)

**Status on Omarchy/Linux: MOCK_ONLY, Windows native generation NOT implemented and NOT verified.**

This package implements `labview_ai.contracts.BuilderPort` without changing the
frozen contract. It packages an approved declarative VI spec into a durable,
file-based job, validates it again at build time, and reports exactly what
happened. It does not contain a LabVIEW VI, does not call NI software and does
not touch hardware.

## Truth table

| Situation | `BuildResult.state` | `validation_level` | Artifact |
| --- | --- | --- | --- |
| `approved=False` | `blocked` | `NONE` | none |
| invalid/tampered spec | `blocked` | `NONE` | none |
| unknown node key | `blocked` | `NONE` | none |
| `myrio_rt` target | `blocked` | `NONE` | none |
| mock backend on Linux | `mock_only` | `NONE` | JSON mock report only |
| native requested, no Windows builder | `blocked` | `NONE` | none, never a fallback mock |
| native completed (future, post-M0) | `completed` | `BUILT` or higher | native `.vi` in `generated/<job_id>/` |

The mock report contains `"executable_vi_produced": false` and explains that it
cannot be opened in LabVIEW. A `.vi` suffix from a non-native adapter is a hard
validation failure; partial artifacts are quarantined, not published.

## Public API

```python
from labview_ai.bridge import BridgeBuilder

builder = BridgeBuilder("/path/to/workspace", backend="auto")
result = builder.build(plan.spec, approved=True)   # approved comes from the human UI gate

assert result.state in {"mock_only", "blocked", "failed", "completed"}
```

`backend="auto"` chooses native only when the native adapter is genuinely
available; on Linux/Omarchy it chooses mock and labels the result. Use
`backend="native"` to require a native build explicitly — it never silently
falls back to mock. Use `backend="mock"` for deterministic offline UI work.

Other methods:

- `builder.describe()` — backend, mock-only flag, native readiness diagnostics.
- `builder.status(job_id)`, `builder.result(job_id)` — persisted reporting.
- `builder.recover()` — reconcile interrupted jobs after a crash or restart.
- `builder.queue.enqueue(...)` — package a job without executing it (used by tests
  and by a future external dispatcher).

## Durable workspace layout

```text
workspace/
  requests/<job_id>/job.json       # immutable approved envelope
  requests/<job_id>/spec.json      # immutable canonical spec
  requests/<job_id>/status.json    # mutable lifecycle snapshot (atomic replace)
  requests/<job_id>/.lease         # per-job execution lease
  index/<idempotency_key>.json     # content-dedup reservation
  staging/<job_id>/                # native builder scratch (empty in mock)
  generated/<job_id>/              # native .vi output only (empty in mock)
  results/<job_id>/result.json     # immutable final result
  results/<job_id>/mock/           # MOCK_ONLY JSON report (mock backend only)
  logs/<job_id>/bridge.log         # redacted JSON-lines diagnostics
  quarantine/<job_id>/<stamp>/     # partial/interrupted work, never published
```

Additive files (`status.json`, `index/`, `quarantine/`, mock report) are bridge
implementation details. The frozen request/result envelope fields match
`docs/INTEGRATION_PROTOCOL.md`; any future protocol change remains a lead-owned
contract decision.

## Safety properties enforced in code

1. **Approval gate.** `BridgePort.build` requires the exact boolean
   `approved=True`; truthy values and persisted `approved=false` are rejected
   before any job directory is created.
2. **Re-validation before queueing and again before execution.** JSON Schema plus
   semantic checks: unique IDs/labels, endpoint direction, type equality,
   required ports, no multiple drivers, no cycles, trusted node keys and target
   compatibility.
3. **Target gating.** `host` is the only bridge-supported target in this
   revision. `myrio_rt` is rejected with `TARGET_NOT_SUPPORTED`; no target
   switching or deployment occurs.
4. **Path confinement.** Absolute paths, `..`, empty/`.` segments, backslashes,
   NUL bytes and symlink components are rejected. All job IDs are canonical
   lowercase UUIDs. VI names are schema-constrained and never used as input
   paths.
5. **Atomic, non-destructive writes.** Manifests/specs/results use a temporary
   file plus atomic no-clobber publish. Existing originals are never replaced;
   mutable status/lease files use atomic replace. A pre-existing `.vi` hash is
   never touched by mock jobs.
6. **Idempotency.** Auto-submitted identical content maps to one job ID via a
   SHA-256 idempotency index. Repeating a job ID returns the immutable result. A
   different spec under the same job ID is rejected as `JOB_CONFLICT`.
7. **Leases and recovery.** A live lease prevents double execution. Each lease
   lasts at least the job's full timeout plus a 60 s grace period (even when the
   300 s baseline TTL is shorter) and is renewed by a background heartbeat while
   the adapter runs, so ownership cannot expire under a slow job. Renewal never
   recreates a missing or stolen lease. Stale leases are cleared; interrupted
   partial staging/generated files are moved into quarantine and recorded as
   `RECOVERED_INCOMPLETE_BUILD` or `INTERRUPTED_BEFORE_BUILD`. File existence is
   never treated as success.
8. **Timeouts and errors.** A job has a bounded deadline. Late results are
   discarded, unexpected adapter exceptions become bounded failures and
   diagnostics are redacted before persistence.
9. **No fabricated VI.** The mock adapter writes only a JSON report. The result
   envelope explicitly forbids `mock_only` + `.vi`, `mock` + `completed`, and
   mock + non-`NONE` validation.
10. **Log hygiene.** JSON-lines events contain IDs, hashes, states and short
    messages only; tokens/passwords/authorization headers are redacted. Full
    prompts/specs are not logged.

## Native gating (blocked until Windows M0)

The native adapter requires all of the following before a native build can be
attempted:

1. Windows host (`platform.system() == "Windows"`).
2. A reviewed M0 evidence JSON file outside the public Git tree, referenced by
   `LABVIEW_AI_M0_EVIDENCE`, with `m0_passed: true`, LabVIEW 2019, VI Scripting
   enabled, a real generated-VI SHA-256 and passed functional tests.
3. A dispatcher location referenced by `LABVIEW_AI_NATIVE_DISPATCHER`.
4. A reviewed native runner. **No runner is implemented in this revision**, so
   native is blocked even with valid evidence.

See `native_labview/README.md` for the manual BuilderProbe/M0 procedure and
`native_labview/BUILDER_SUBSET_PLAN.md` for the only planned post-M0 subset.
The fill-in record is `native_labview/M0_WORKSHEET.md`.

## Tests

```bash
.venv/bin/python -m pytest tests/bridge -q
```

The suite has no NI/LabVIEW dependency and runs on Linux. It covers traversal,
symlink escapes, no-clobber writes, schema/semantic rejection, approval gating,
target gating, mock truthfulness, idempotency, leases, timeouts, recovery,
quarantine, redaction and native gating. A green suite proves the Python bridge
only; it is **not** evidence of native VI generation.
