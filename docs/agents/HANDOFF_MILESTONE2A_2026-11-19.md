# Milestone 2A handoff — grounded Studica knowledge

## Release status

Milestone 2A is complete on branch
`feat/milestone-2a-grounded-knowledge`, based on the verified Milestone 1 tree
from PR #18 (`f9b2a1a`). The existing desktop architecture and UI were reused;
no executable was rebuilt and no native or physical myRIO operation was run.

## Implemented

- Added validated aliases, reported/candidate part numbers and source references
  for the Studica kit inventory, including motor mounts, hubs, gussets and
  inside-corner brackets.
- Added a distributable offline claim registry with source-scoped statements,
  conditions, applications, compatibility checks, risks and next engineering
  steps for motors, brackets/braces, chassis placement, myRIO, MD2, battery,
  sensors, camera, navigation and lift/gripper.
- Extended the existing deterministic assistant response with structured
  evidence fields while preserving the original answer, component, source,
  next-action and caveat contract used by the CLI and desktop.
- Implemented K01-K16 policies for identity mismatches, MD2 channel ownership,
  conditional current arithmetic, missing geometry, version conversion,
  privacy/safety refusals and unmeasured hardware results.
- Kept candidate geometry conditional: a different motor label suppresses the
  62688 dimensional reference and requests a new label/datasheet review.

## Evidence recorded on Windows 10 / Python 3.12.16

- Added 16 regression cases after review covering label mismatches, paraphrases,
  focused claim display, reduced legacy catalogs, emitted fields and identity collisions.
- Full `pytest -q`: 347 passed, 5 skipped in 11.83 seconds. The existing skips
  require Windows symlink privilege and are not evidence those cases passed.
- `ruff check .`: passed.
- `compileall -q src`: passed.
- `scripts/doctor.py`: passed; native LabVIEW M0 remained NOT CHECKED.
- Representative CLI checks returned source-linked 62534 guidance, correctly
  limited one MD2 to two independent channels, and suppressed candidate motor
  geometry for the conflicting `XYZ-42` label.
- Diff/secret/binary audit found no generated executable, VI, LabVIEW project,
  DLL, key, credential, private source body or proprietary CAD/manual payload.

## Evidence boundary

The registry contains curated metadata and public/team reference URLs, not the
contents of Drive files. Its `reference_only` claims cannot authorize wiring,
deployment, motor power or hardware success. All recorded component test states
remain `unverified` or `not_started`; `hardware_tests_claimed_passed` remains 0.

## Next milestone boundary

Do not treat this handoff as measured CAD, an approved wiring/pin map, a fuse
selection, native VI evidence, SLAM readiness or physical robot acceptance.
Milestones 2B/2C and physical myRIO testing were intentionally not started.
