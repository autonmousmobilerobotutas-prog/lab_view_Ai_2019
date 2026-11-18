# Agent-ready execution plan — whole robot and kit assistant

**Parent:** [whole-robot blueprint](../design/START_HERE.md)  
**Scope:** Proactive design assistance for the team's *actual* Studica/myRIO pick-and-carry robot. Code the new features incrementally; no AI-only LabVIEW feature tunnel vision.  
**Current GitHub structure:** Parent upgrade PR #6 is **unmerged** as of this handoff; this design branch is stacked on top of it. **Do not cherry-pick these designs into main without merging/integrating their parent feature branch.**

## 1. Separation between people and coding agents

**Three student engineers** are the physical project team. They can distribute review/inspection tasks among themselves. **Six software-agent lanes** below are coding responsibilities, **not six required students**. A single student can lead multiple agent outputs, and agents can run sequentially if simultaneous access is unavailable.

The existing AGENTS.md A/B/C code ownership remains authoritative unless the **lead/integrator** changes it in a reviewed PR. Do not allow two agents to edit the same path concurrently. Specialist mechanical/electrical/navigation agents contribute through **non-overlapping new folders and reviewed PRs**, while Lead controls shared schemas, top-level docs, package deps and integration.

## 2. Agent lanes / owned paths / outcomes

| Lane | Role | Exclusive implementation paths (proposed assignment) | Required review/approval |
| --- | --- | --- | --- |
| K / existing A | Knowledge retrieval & assistant reasoning | `src/labview_ai/knowledge/**`, `src/labview_ai/robot/**`, `tests/robot/**`, `tests/knowledge/**` | Lead reviews any changes to existing robot catalog; no other agent edits these |
| L / existing B | LabVIEW/NI bridge and verified VI generation | `src/labview_ai/bridge/**`, `native_labview/**`, `tests/bridge/**` | NI M0 proof and lead; no claims of native generation before Windows evidence |
| U / existing C | Desktop UX, Qt and offline UI tests | `src/labview_ai/ui/**`, `tests/ui/**` | Lead; never perform physical robot operations |
| M | Mechanical, CAD constraints and geometry | `src/labview_ai/engineering/mechanical/**`, `tests/mechanical/**`, `docs/mechanical/**` | Mechanical domain reviewer for actual mount/loads; Lead owns shared layout schema |
| E | Electrical/connector reasoning and safety checks | `src/labview_ai/engineering/electrical/**`, `tests/electrical/**`, `docs/electrical/**` | Electrical reviewer on pin maps/rated values; no hardware connection |
| N | Control, navigation, vision, simulation guidance | `src/labview_ai/engineering/navigation/**`, `tests/navigation/**`, `docs/navigation/**` | Robotics domain reviewer; ROS runtime independent of LabVIEW native bridge |

**Lead creates the common `src/labview_ai/engineering/__init__.py` package before agents start; specialist agents own only their domain subpackages.**

**Integrator-only:** `AGENTS.md`, `pyproject.toml`, `schemas/**`, `docs/agents/**`, `docs/design/**`, `README.md`, `.github/**`, shared contract modules, `design/robot/layout_concept.v1.json`. Agents request changes via issues/PR notes; Lead makes cross-cutting changes. Shared functions must use contracts that do not import ROS/NI/Qt in the lightweight backend.

## 3. Implementation waves (acceptance-gated, not fictitious deadlines)

### Wave 0: baseline integration and project evidence

Lead merges or rebases PR #6 after full offline tests; checks catalog IDs and source links; runs schema/design tests from this PR; records package versions and CI outputs. **Blocker:** no unverified hardware or LabVIEW claims in README.

### Wave 1: knowledge/RAG and mechanical/electrical reasoning (can parallelize)

- **K1:** Build local source ledger and FTS search for **licensed/authorized** documents, unit-aware part facts, duplicate/conflict detection. Support version/part number and confidence.
- **M1:** Implement measured-geometry worksheet and bracket-fit validator that distinguishes actual measurements from reference CAD. Enforce clearance/center-of-mass checks only when dimensions/masses exist; otherwise return a **blocked-with-measurements-needed** result.
- **E1:** Implement pin reservation/voltage-domain checker for MD2 as datasheet-backed **reference**. Detect AI0/AI1 conflicts; no wiring outputs without actual board revision.
- **U1:** Add component explorer, mounting overview, source badges/links and unknown-measurement checklist. Keep UI read-only and offline first.

Lead writes interface contract first: `PartQuery`, `EvidenceClaim`, `EngineeringCheck`, `ProposedAction`, `ApprovalState`. API shape, errors and source semantics must be frozen before agent implementation.

### Wave 2: practical user workflows (can parallelize)

- **K2:** Route "brace", "motor mount", "battery", "vision" aliases, grounded answers and proactive next checks. Evaluate at least 14 acceptance scenarios in test matrix.
- **M2:** CAD bill of materials + wheel-axis/Jacobian and load/sweep analysis **from actual supplied measurements only**.
- **E2:** Full pin ownership candidate registry, power budget worksheet and signed schematics handoff; exact physical pin mapping waits for hardware evidence.
- **N1:** Simulated odometry/ROS 2 readiness/SLAM capability analyzer; distinguish LaserScan, tf and local odom.
- **U2:** Multi-domain chat and design proposal review; separate consultation from native VI build approvals.

### Wave 3: NI native and robot software, after evidence

- **L1:** Run Windows LabVIEW 2019 32-bit + myRIO Toolkit M0 probe; log actual VI generated/reopened/runnable.
- **E3/M3:** Physically inspect chassis, verify drivers and cables; independent electrical/mechanical signoff **outside the assistant**.
- **L2/N2:** After signoff, implement verified motor/encoder low-level subVI examples, navigation protocol stub and simulation tests. **No AI agent auto-deploy**.

### Wave 4: integration and academic project release

- K3: synchronize a user-approved Drive file index, not blind private contents; evidence lifecycle and citation tests.
- U3: project dashboard, logbook, report claim checker and presentation status (all source-grounded).
- N3: visual ball detection benchmark and stationary pick/place sequence; only physically test with signed interlocks.
- Lead: release candidate after acceptance and safety review.

## 4. Minimal interface contract for every new engineering module

~~~python
@dataclass(frozen=True)
class EngineeringCheck:
    domain: str
    status: Literal["pass", "fail", "blocked_missing_evidence"]
    summary: str
    source_ids: tuple[str, ...]
    measurements_required: tuple[str, ...]
    hazards: tuple[str, ...]
    proposed_actions: tuple[str, ...]
    # This object has NO hardware-actuation method.
~~~

**This is a design sketch**: do not paste into a shared public contract without lead review and tests. Claim `pass` only for **software-level logical checks**; physical gate signoff requires independent evidence.

## 5. Worktree and PR workflow

Start from a **lead-approved base SHA** after PR #6 integration. Each agent:
1. Reads `AGENTS.md`, `docs/design/START_HERE.md`, relevant engineering design, `docs/design/TEST_MATRIX.md`, and this plan.
2. Confirms assigned issue, exclusive directories, source data permissions and no overlapping changes.
3. Creates independent worktree/branch, packages only new, small, tested logic.
4. Records what was actually tested: `python -m pytest -q`, `python -m ruff check .`, `python -m compileall -q src` and domain tests.
5. Commits, pushes, opens PR with changed files, example inputs/outputs, evidence, screenshots if appropriate and known gaps.
6. Integrator reviews truth labels, safety, license/Drive privacy, missing dimensions and requested API additions. **No automatic merge.**

Proposed branch naming: `agent/robot-knowledge-v1`, `agent/motor-mount-fit-v1`, `agent/md2-pin-audit-v1`, `agent/robotics-sim-gates-v1`, `agent/robot-ux-v1`. Names are **recommendations**, not branches claimed to exist.

## 6. Acceptance before software "complete"

- Hardware status still unverified unless reviewed real test record exists.
- Demonstrated grounded answer for motor mount, battery location, MD2 I/O, IMU, camera, arm and SLAM.
- No invented bolt pattern or pin number, all source references are attributable, all driver conflicts reported.
- Chat assistant is offline by default and has **no** direct actuating action.
- The old LabVIEW builder remains MOCK_ONLY until verified Windows M0.
- Complete tests pass on a freshly cloned supported system; failure outputs attached, no fabricated CI status.
- Task handoff document lists blockers, decision requests and follow-up engineer owner.

## 7. Agent handoff format

~~~text
LANE / ISSUE:
BRANCH / HEAD SHA / PR:
GOAL + SCOPE:
IMPLEMENTED FILES:
API/SCHEMA CHANGES (lead-owned, proposed?):
SOURCE REFERENCES AND LICENSE CHECK:
TEST COMMANDS ACTUALLY RUN + RESULT:
EXAMPLES WITH CORRECT EVIDENCE LABELS:
WHAT IS STILL UNKNOWN OR BLOCKED:
SAFETY REVIEW / SIGNOFF REQUIRED:
NEXT AGENT INPUT:
~~~

## 8. Implementation issue tracking

Use [Full robot issue board](FULL_ROBOT_ISSUE_BOARD.md) to assign the already created GitHub issues #7–#16. Issues are planning tasks, not promises that any automated agent is running.

## 9. Human-engineering milestone responsibilities

| Human engineer role | Inspection/review duty | Output |
| --- | --- | --- |
| Student 1 / electrical and embedded lead | actual MD2 board count, motor/encoder labels, myRIO 2019 setup, power schematic and emergency-disable design | electrical E1 and NI L1 evidence |
| Student 2 / mechanical lead | full inventory, exact dimensions, four motor brackets, wheel orientation, lift/gripper stability | mechanical M1 measurements and CAD |
| Student 3 / software, navigation and vision lead | camera calibration, sensor time sync, simulation, state machine, ROS readiness and demonstration logs | navigation/vision tests and report traceability |

All three contribute to report, slides, logbook and peer review; change roles if necessary, but do not treat the historical four-person/two-motor Drive roadmap as this team's current configuration.
