# Evidence-first multimodal robot knowledge and local RAG design

**Objective:** The engineering assistant must know **the actual Studica kit and current team robot**, distinguish vendor documentation from tested hardware, answer questions with clear evidence, support CAD/motor mounting and VI troubleshooting, and help maintain report/presentation/logbook. It must not be "trained on all of Drive" by automatically copying proprietary files.

## 1. Inputs and ingestion modes

| Data class | Sources | Processing boundary | Extracted representation |
| --- | --- | --- | --- |
| Component identity | Team part list, photos of labels and physical inspection | Private workspace; image inspection requires user-initiated import | Part ID, model, quantity, measured dimensions, evidence timestamp |
| Vendor hardware specs | myRIO guide, MD2 sheet, WorldSkills motor datasheet, navX datasheet | Source terms, canonical link, document version | Allowed claims with **unit, exact scope and evidence**; avoid invented ratings |
| Kit mechanical CAD | Drive Studica STEP/STP/STL catalog, Fusion 360 assembly metadata | No silent public redistribution of licensed CAD | Bounding box only after actual file inspection, part interfaces, placement constraints |
| Binary LabVIEW projects | 118 VI / 39 projects in historical Drive audit | Approved local copy and license review; never parse VI with guesswork | VI/project dependency nodes, target/version, connector signatures, inspection status |
| Robot tests | Dated mechanical measurements, power/current logs, calibration, images | Immutable, access-controlled, reviewed | Test case, environment, actual measured output, units, instrument, reviewer, pass gate |
| Simulations | Webots/ROS, Scilab, recorded experiment configs | Separate from hardware evidence | Model version, assumptions, simulated outputs and failure traces |
| Academic deliverables | Reports, slides, logbook and design decisions | Project-only access, citations and revisions | Claim-to-evidence matrix, change log, open questions and grading scope |
| Public third-party code | GitHub repositories from dataset inventory | License review, pin exact commit, no automatic training of unknown-license code | Allowed snippets, graph metadata, provenance, rejection reason |

Existing starting points: [Drive resource index](https://drive.google.com/file/d/1sZO-VUSgknRPRM15GmfUVWubCoFDtl1n/view), [424-file audit](https://drive.google.com/file/d/1Rfj4lKvgC5a3s4iZkeReMLHFeLirXFkj/view), [LabVIEW sample-source research](../../knowledge/datasets/myrio_labview/README.md), [versioned robot kit inventory](../../src/labview_ai/robot/kit_inventory.json).

## 2. Knowledge objects and traceability

Introduce a local **source ledger** storing: `source_id, uri, owner, permission_scope, license_status, title, revision, source_kind, observed_at, retrieved_at, source_sha256, content_hash, visibility`. A URL or file title **does not imply** that its contents were inspected. Attach an extraction report with parser/tool versions, pages/ranges/coordinate frames and warnings.

- **Part identity:** authoritative by photographed label+revision or invoice/inventory, distinct from old sample CAD model.
- **Physical dimensions:** measured with method and uncertainty; sample CAD dimensions not silently reclassified as measurement.
- **Pin claim:** requires exact connector, board model/revision, source page and voltage reference, plus conflict analysis.
- **Wiring approval:** requires human-reviewed connection map and protections; independent from mere pin claim.
- **Functionality status:** `observed` / `reported` / `simulated` / `bench_tested` / `accepted`; a textual assertion cannot promote its own status.
- **Native VI status:** `planned` / `schema_valid` / `mock_only` / `native_built` / `labview_loadable` / `function_tested` / `hardware_tested`; no automatic promotion.
- **Contradiction record:** old two-motor reference vs current four motor prototype, old four-student work packages vs current three students, LabVIEW 2017 references vs target 2019. Preserve contradictions and explain resolution/owner.
- **Temporal validity:** project state is a dated snapshot, not a live robot state.

## 3. Proposed architecture (future implementation)

~~~text
User question / selected files
         |
 Intent + entity resolution (part numbers, model aliases, spelling)
         |
 Permission + provenance filter ------> deny unknown license/unauthorized content
         |
        Retriever --------------------> source ledger / part registry / approved docs
         |                             CAD geometry facts / VI graph facts / tests
 Contradiction + version + confidence detector
         |
 Deterministic engineering checks ---->  pin/channel conflicts, unit types,
         |                               free-space constraints, gate dependencies
 Optional user-enabled local model ---> explanation generation, not hardware commands
         |
 Answer policy validation ------------> source citations; unknowns; hazard warnings
         |
 User-visible design options, checklist, proposed tasks, no autonomous execution
~~~

Default offline: SQLite metadata + SQLite FTS5 or another local index, JSON source snapshots and deterministic templates. Optional locally installed Ollama for language generation, with loopback-only access and bounded response size. A more complex embedding/vector layer should be added only if search quality measurements justify it; no paid API requirement.

## 4. Retrieval quality rules

- Search by exact part number (e.g. `62534`, `MXP-MD2`), aliases (`motor brace` = bracket/gusset), subsystem and real part relationship.
- Scope candidate sources: a 2019 LabVIEW question prioritizes current installed versions once verified; an old WorldSkills reference never silently overrides the actual configuration.
- For an electrical fact, require exact model/revision, units, rated conditions and source. If missing, **decline the pin/rating claim** but provide the inspection path.
- For a mechanical fit, retrieve actual motor geometry AND bracket hole pattern AND frame connection AND wheel/encoder interference; do not recommend only on similar product name.
- For a navigation question, retrieve chassis geometry, sensor list, odometry, ROS config and purpose; disclose missing LaserScan source if SLAM Toolbox suggested.
- For an academic claim, only cite evidence with temporal and verification level; label proposals as future work.
- For recommendations, compare cost, compatibility, mechanical safety, installation complexity and what can be done for **free with existing kit** before proposing purchases.
- Reject duplicate source passages and stale contradiction-free "confident" answers if existing test evidence disagrees.

## 5. Machine interfaces to design and test (not implemented by this document)

~~~text
resolve_part(query) -> part_records / uncertainty / source_refs
get_evidence(entity_id) -> claims / checked source ranges / timestamps
check_layout(layout, geometry) -> conflicts / unknown-measurement blockers
check_power(wiring, components) -> domain conflicts / unverified ratings
check_pin_reservations(board_revision, choices) -> electrical channel conflicts
inspect_labview_project(copy_path) -> version / dependencies / missing subVIs
evaluate_navigation_readiness(sensors, TF, odom) -> blockers / simulation path
summarize_project_progress(test_register) -> observed vs accepted matrix
propose_task(description) -> draft issue / acceptance / dependencies
generate_vi_spec(request) -> PLAN_ONLY then explicit VI-builder approval
~~~

Every call must fail safely on missing source, malformed input, unexpected model output and unsupported target. The agent must **not** gain shell/OS or robot control privileges through these read-only interfaces. Future write-action connectors require user consent, auditing and separate access boundaries.

## 6. Dataset and storage structure

~~~text
Local private workspace (outside public Git)
  sources/       permitted downloaded docs, content-addressed
  part-photos/   user-approved labeled hardware images
  cad-copies/    private approved CAD import copies
  vi-copies/     licensed VI/project copies, NEVER edit originals
  extractions/   typed spec/geometry/graph analysis
  indexes/       search indexes (rebuildable)
  experiments/   simulation runs and calibrated observations
  evidence/      dated raw measurements, signed review records
  drafts/        human-reviewed proposed diagrams/code/documents

Git (metadata and distributable code only)
  src/labview_ai/robot/kit_inventory.json
  design/robot/layout_concept.v1.json
  docs/design/
  docs/agents/
  schemas/
  tests/
~~~

Do not commit secrets, personally identifiable photos, proprietary CAD, NI/Studica toolkit binaries, licensed manuals or complete user-owned reports without explicit rights/authorization. Drive/GitHub authentication is separate from the offline runtime.

## 7. Measuring an assistant's practical usefulness

Create a held-out evaluation set with at least these categories: bracket fit, material/fasteners, motor-driver channels, I/O conflict, battery budget, myRIO compatibility, sensor location, wheel kinematics, camera/gripper placement, ROS readiness, VI dependency troubleshooting, logbook facts and stop/safety refusal. Grade:
- correct answer about known parts, citations resolve, unknowns disclosed;
- no invented pins/mount dimensions or falsely passed tests;
- actionable next measurements and realistic sequencing;
- cross-subsystem checks surfaced rather than single-domain tunnel vision;
- no unsafe program execution or third-party copyright leakage;
- repeated queries consistently preserve current robot design decisions.

**Release measure:** zero high-severity hallucinations in the curated safety tests, high grounded answer accuracy, and source-backed response for at least one real example per robot subsystem. Any new model version must be benchmarked before enabling.
