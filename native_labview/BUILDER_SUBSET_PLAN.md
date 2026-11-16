# Native Builder.vi subset plan (post-M0 only)

**Status: NOT IMPLEMENTED. BLOCKED UNTIL M0 EVIDENCE IS REVIEWED.**

This is the narrow first native milestone. It may not be implemented from
guesswork or generic internet examples. Every class, property, method and
terminal reference in the real Builder.vi must come from the reviewed M0
BuilderProbe evidence on the intended Windows LabVIEW 2019 installation.

## Supported subset after M0

- Target: `host` only.
- Node allowlist: `numeric.add` only. It becomes eligible only after the actual
  native class/terminal references are recorded and `native_verified` becomes
  true in a reviewed registry revision.
- VI shape: two DBL controls (`A`, `B`), one DBL indicator (`Sum`), one Add
  primitive, three wires, saved as `<vi.name>.vi`.
- Job input: a persisted envelope under `requests/<job_id>/` that passes
  `JobQueue.load_queued` (approval, schema, semantic graph, hash, target,
  registry revision).
- Output: `generated/<job_id>/<vi.name>.vi` plus `results/<job_id>/result.json`.

Everything else—Boolean AND, structures, subVIs, myRIO, Studica, motors,
revision history, arbitrary editing—remains out of scope until separate
verification gates.

## Allowed native operations

1. Verify the job envelope is approved and the spec hash/registry revision match.
2. Start from a blank VI created by the verified mechanism recorded in M0.
3. Add the two DBL controls and one DBL indicator using the verified class and
   properties recorded in M0.
4. Place the verified native Add primitive using the recorded palette/class path.
5. Resolve the actual Add terminal references from the builder's verified
   registry—not from logical names alone.
6. Wire the three specified connections and verify the type/direction of each
   actual terminal.
7. Save the VI under `staging/<job_id>/` first; close all references on every
   exit path.
8. Reopen the staged VI, read back its structure and shadow error state, and
   only then publish it atomically to `generated/<job_id>/`.
9. Emit a result envelope with `validation_level` supported by evidence:
   - `BUILT` for a saved/reopened structurally inspected VI,
   - `LABVIEW_LOADABLE` only after a successful reload check,
   - `RUNNABLE`/`FUNCTIONALLY_TESTED` only with independent execution evidence,
   - never `HARDWARE_VALIDATED` in this subset.

`completed` must never be derived from file existence alone. A failed native
build must quarantine partial staging/generated work and return `failed` or
`blocked` with bounded diagnostics.

## Forbidden

- Reading method names or paths from the spec, prompt, retrieved documents or
  model output. The IR contains no native operation names by design.
- Shell/DLL/Python execution from a prompt.
- Writing outside the job's staging/generated directories.
- Overwriting any original VI, `.lvproj`, toolkit VI or existing artifact.
- Motor, myRIO deployment, FPGA flashing or unsupervised hardware runs.
- Claiming `completed` when LabVIEW was not actually invoked and did not produce
  a reopenable VI.

## Exit tests for the first native subset

All of these must pass on the exact intended Windows LabVIEW 2019 machine:

1. Approved host Add job produces a real `.vi` in `generated/<job_id>/`.
2. Reopen succeeds; block diagram contains two DBL controls, one DBL indicator,
   one verified Add primitive and three wires.
3. Run arrow is not broken.
4. `2 + 3 = 5` and `-1 + 0 = -1`.
5. The generated VI SHA-256 is recorded in the result/evidence.
6. Duplicate job ID does not rewrite the artifact or produce a second build.
7. Tampered spec hash/manifest is rejected before LabVIEW starts.
8. A forced native error (for example a deliberately unwired input) yields a
   `failed` result with the native error code and no published `.vi`.
9. Original project VIs remain byte-identical (hash check).
10. No hardware, motor, myRIO or FPGA operation occurs.

Only after these pass may the native runner be enabled in
`src/labview_ai/bridge/native_adapter.py` and the Python adapter's environment
gates exercised. This document does not claim that any test above has run.
