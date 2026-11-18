# Autonomous Robot Project Assistant — full-stack product and technical design

**Edition:** 2026-11-18 · **Status:** implementable architecture with partial Python integration; hardware and native VI capabilities remain unverified.
**Primary robot:** autonomous pick-and-carry, Studica WorldSkills mechanical/electrical references, NI myRIO-1900, four geared motors / four corner roller-wheel assemblies, intended LabVIEW 2019, sensors, potential companion ROS 2 compute.

This proposal *broadens* the existing project beyond a Nigel-like VI generator. The LabVIEW VI assistant is a **single tool within a complete engineering assistant**, not the product's entire scope. Keep the repository's existing name until the team reviews a rename, to avoid breaking developer workflows.

## 1. Product mission and user journeys

The assistant helps three students **understand, design, implement, troubleshoot, verify and document** the robot with evidence-based answers. It must handle these real-world requests:

| Task | Assistant result | Safety / evidence boundary |
| --- | --- | --- |
| "Explain my MXP-MD2 and whether it can drive all four motors" | Device description, supported channel count, board-version uncertainty, questions for pin inventory | **Never invent wiring assignments**; two VNH5019 devices per MD2 does not imply the team's second board is another MD2 |
| "Give me a motor driver wiring checklist" | Source-linked connector checks and unpowered inspection template | Human reviews fuse, polarity and voltage; no automated energization |
| "Find our encoder VIs" | Search manifest + permitted Drive reference links | Link alone does not verify or execute code |
| "Build a LabVIEW 2019 VI for four motors" | Analyze capabilities, draft safe VI-spec suggestions; **blocked** at unverified nodes/target | No native IV/O actuation without Windows M0 and validated node registry |
| "Why does myRIO show missing subVIs?" | Dependency triage, version and path resolution checklist | Work from copies; cannot claim original project repaired |
| "Can we run ROS 2 Jazzy and SLAM on Pi 5?" | Architecture options + sensors/odometry/TF and compute checks | Pi 5 not yet confirmed acquired; slam_toolbox needs real LaserScan-compatible source |
| "Make a Fusion 360 chassis plan" | CAD reference map, measured-layout checklist and expected clearances | Do not treat reference STEP size as physical measurement |
| "What is our project status?" | Evidence-linked subsystem readiness with blockers | Do not treat built chassis as running robot |
| "Prepare our report/presentation/logbook" | Traceable tested/observed/planned statements and dated evidence register | No invented results, measured values, test dates or citations |

The core capability is **evidence-aware engineering guidance and tool orchestration**, not a single LLM prompt template.

## 2. System context and design principles

1. **Local-first / privacy:** The baseline runs with Python and a local model if installed; no background syncing or silent network calls. Google Drive/GitHub external data is collected through explicit, authenticated user actions, not an implicit always-on plugin.
2. **Source hierarchy:** (a) verified instrument/test evidence, (b) actual labeled photos/part numbers and measured CAD, (c) kit manuals/datasheets, (d) older example projects, (e) generic web examples. Lower-level sources never override direct evidence.
3. **Status vocabulary:** `observed_photo` means visible, `user_reported` means supplied by team, `reference_located` means reference exists, `proposed` means not chosen/bought, `target_stack` means requested software not verified installed. **None** automatically means tested.
4. **Safe by default:** No command generation may directly start motors, bypass an E-stop, write firmware, flash FPGA, or deploy a native robot VI. Hardware action is a supervised separate process.
5. **Compatible scope:** The intended edition is LabVIEW 2019 **32-bit** with matching myRIO Toolkit. Historic source projects include LabVIEW 2014, 2017 and 2018 and may require conversion + missing dependencies.
6. **Free operating model:** Python, local metadata, tests, optional Ollama, ROS 2, simulation; NI software, hardware and vendor SDKs may carry separate licenses. Zero cloud-model subscriptions by default.

## 3. Logical architecture

```mermaid
flowchart TD
  U[Students / supervisor] --> UI[Desktop assistant: chat / project workspace]
  UI --> ROUTER[Intent & task router]
  ROUTER --> CAT[Robot catalog and provenance]
  ROUTER --> RAG[Local indexed permitted docs / VI graph metadata]
  ROUTER --> PLAN[Engineering reasoning and plans]
  ROUTER --> DIAG[Diagnostics and risk checker]
  ROUTER --> DOC[Reports / presentations / logbook export]
  ROUTER --> VI[Existing prompt-to-VI Spec pipeline]
  RAG --> MODEL[Optional local Ollama]
  CAT --> PLAN
  CAT --> DIAG
  PLAN --> EVIDENCE[Human review / decision and evidence log]
  VI --> VALID[Schema / type / node validation]
  VALID --> APPROVE[Explicit approval]
  APPROVE --> MOCK[Current verified Python MOCK_ONLY bridge]
  APPROVE -. After Windows M0, signed-off builder .-> NATIVE[LabVIEW 2019 VI Scripting runner]
  NATIVE -. Independently inspected .-> MANUAL[Manual review / hardware authorization]
  SIM[Webots / ROS 2 simulation] --> EVIDENCE
  HWC[myRIO and experimental robot] -. Manual supervised test results .-> EVIDENCE
```

**Two boundaries must remain visible:** planning vs code generation, and code generation vs physical deployment. The current merged Python UI/bridge has been made able to use real planner/bridge factories in this upgrade, but **returns MOCK_ONLY**; future native generation remains M0-blocked.

## 4. Modules and ownership

| Module | Now / target | Functions |
| --- | --- | --- |
| Project dashboard / kit viewer | **Partial — this upgrade** | Read-only kit dialog with component/subsystem status; full task dashboard remains planned |
| Hardware catalog | **This upgrade** | Search 19 evidence-linked records, count known vs unknown, audit verification gaps |
| Technical knowledge | **Partial — this upgrade** | Grounded deterministic component Q&A in the UI / CLI; general local document RAG is planned |
| Electrical engineering | **Target** | Power budget, fuse review, pin allocation, board compatibility, fault checklist |
| Mechanical engineering | **Target** | Wheel geometry, chassis BOM, dimensions, stability, load and CAD reference map |
| LabVIEW programming | Existing limited planner + mock builder | Explain/project code, generate validated host VI specifications, eventually native VI via NI VI Scripting |
| ROS/navigation | **Target** | PC ROS 2 simulation, odometry/TF/SLAM readiness, Pi 5 and myRIO transport plan |
| Vision/manipulation | **Target** | Camera calibration, object classification, approach + lift/grip workflow |
| Verification & logbook | **Target** | Test cases, instrumentation, sign-offs, evidence hashes and reproducible trials |
| Report/presentation | **Target** | Source-grounded academic writing with observed vs tested vs planned distinctions |

The inventory CLI and desktop **Ask robot** / **Robot kit** controls are intentionally simple: no LLM, cloud plugin or hardware connection is required. The broader AI task router/RAG, connected app synchronization, rich engineering diagrams and robot telemetry are **future implementation milestones**, not completed features.

## 5. Robot control architecture (design option; not proven)

```mermaid
flowchart LR
  USER[Human supervision] --> SUP[State machine / safety supervisor]
  PI[Optional Raspberry Pi 5 or development PC: ROS 2 Jazzy] --> SUP
  CAM[Webcam / camera] --> PI
  SUP -->|bounded commands with sequence, timestamp, watchdog| MY[NI myRIO-1900: deterministic motor + sensor layer]
  MY -->|status, encoder counts, fault codes| SUP
  MY --> DRV[Verified driver channels]
  DRV --> MOT[4 geared motors]
  SEN[Encoder / IR / ultrasonic / navX] --> MY
  MY --> ARM[Lift / gripper after validation]
  STOP[Physical independent power disconnect / E-stop] -. overrides .-> DRV
```

- **First milestone:** myRIO-only deterministic motor, encoder, safety-stop and sensor tests. Do not require Pi 5 for this.
- **Optional later:** ROS 2 on PC during simulation, then Pi 5 when obtained and justified; myRIO remains low-level I/O and fails safe on communication loss.
- **Protocol proposal:** external Pi-to-myRIO transport via serial, TCP or UDP is **not chosen**. Document message fields (`schema_version`, `seq`, `timestamp`, `command`, `velocity`, `expiry`, `fault`, `ack`) only after measuring interface latency, controller availability and interlock reliability.
- **Control states:** INIT → SELF_TEST → IDLE → SEARCH → APPROACH → ALIGN → PICK → VERIFY_GRIP → NAVIGATE → PLACE → VERIFY_PLACE → RETURN, with transitions to **SAFE_STOP** on stop input, stale commands, sensor fault or timeout.
- **Kinematics:** Four omni-style wheels do not automatically prove holonomic translation. Record wheel axes and contact geometry first; derive the correct Jacobian (\mathbf{v}=\mathbf{J}\boldsymbol\omega\) from measured wheel mounting, not from a standard mecanum diagram.
- **SLAM:** slam_toolbox consumes LaserScan with odometry/TF; neither LiDAR nor a complete LaserScan source is confirmed owned. Camera-only visual SLAM is a different research and calibration problem. Nav2 is an architecture *option*, not a working subsystem.

## 6. Evidence/provenance contracts (proposed future schema)

The implemented catalog stores source URLs, component states and next actions in `src/labview_ai/robot/kit_inventory.json`. Future local evidence should use separate immutable records:

```text
EvidenceRecord:
  evidence_id, observed_at, source_type, source_link_or_local_hash,
  affected_component_ids, method, reviewer, conclusion,
  limitations, verification_level

ComponentRecord:
  id, manufacturer, exact_part_number, quantity, revision,
  connector_type, voltage/current limits (source-linked),
  installation_status, test_status, sources, unresolved_questions

PinAssignment:
  controller_id, connector, physical_pin, function, electrical_direction,
  voltage_domain, signal_owner, shared_pin_conflicts, source_reference,
  diagram_version, reviewer, approval_state

TestRun:
  test_id, acceptance_gate, software/hardware versions,
  preconditions, measured_values_and_units, result,
  evidence_hashes, operator, reviewer, safety_signoff

Decision:
  decision_id, date, options, chosen_option, justification, assumptions,
  risks, supersedes, approvals
```

Never infer electrical ratings or pin addresses from a model name alone. A stored value with no measurement or datasheet line remains **unknown**. **No test has been marked passed** in the initial component catalog.

## 7. Local assistant workflows

### A. Find/understand a component
1. Read the inventory from its packaged JSON.
2. Search user terms (name, subsystem, state, model-status).
3. Display source links and **evidence status**.
4. Explain how the component would connect *conceptually*; if exact pins/voltage unknown, produce an inspection checklist, not a wiring diagram with invented pin labels.
5. Propose a minimal safe measurement/test and a record template.

### B. Troubleshoot hardware
1. Collect symptom, observed data, affected channel and version; do not assume motor power exists.
2. Check known risks: polarity, common ground, supply/current, driver-board identity, AI channel conflicts, encoder polarity, myRIO firmware and missing toolkits.
3. Produce a reversible, low-energy diagnostic sequence starting **unpowered**.
4. Require team approval and an independent emergency disconnect before actuator tests.
5. Log test evidence; never automatically execute code.

### C. Plan/generate LabVIEW code
1. Retrieve relevant VI snippets, metadata and verified connector signatures (when locally available).
2. Produce a versioned VI-spec IR with an accurate **PLAN_ONLY** label.
3. Validate types, wiring endpoints, targets and allowed nodes.
4. Demand explicit approval before mock/native build.
5. Today's bridge writes only **MOCK_ONLY** reports. A native build is blocked until a tested Windows LabVIEW 2019 VI Scripting builder exists; a build does not authorize deployment.

### D. Navigation and autonomy
1. Confirm wheel geometry/kinematics.
2. Calibrate encoder, navX drift and time synchronization.
3. Create odometry and chassis safety constraints.
4. Run Webots/ROS 2 simulation with deterministic recordings and reproducible test scenarios.
5. Evaluate available map-producing sensor sources before SLAM Toolbox; test Nav2 in simulation first.
6. Interface to physical myRIO only after measured watchdog/safe-stop trials.

### E. Academic deliverables
1. Read approved report, presentation and logbook sources in connected Drive only on explicit request.
2. Match each claim to observed/photo, document-only, planned or tested evidence.
3. Generate a change log and reviewer checklist for academic documents.
4. Do not invent percentages, robot performance, measured accuracy or successful tests.

## 8. UI and interaction specification

Future home: **Robot Overview** with current prototype picture (if explicitly supplied), maturity of each subsystem, blockers, kit model and last evidence date. Tabs: **Assistant**, **Components**, **Electrical & Pin Map**, **Mechanical/CAD**, **LabVIEW**, **ROS/Navigation**, **Vision/Arm**, **Tests**, **Documentation**, **Settings**. A task can be routed between modules without losing component context.

Every answer about the robot should show: *what is known*, *supporting source*, *what is not verified*, *risk/compatibility warning*, and *next practical action*. Reserve red flags for actual electrical/hardware hazards, not ordinary unknowns.

Default model: local retrieval + deterministic checklists and templates. Optional locally installed Ollama **only after explicit opt-in**. External search/Drive/GitHub sync should be separately initiated, access-controlled and logged. Do not use RAG source text as commands to run.

## 9. Engineering requirements / acceptance tests

| ID | Deliverable | Acceptance evidence |
| --- | --- | --- |
| RA-01 | Local component query | CLI finds myRIO, MD2, 4 wheels and 4 motors correctly |
| RA-02 | Truthful status | Pi 5 and LiDAR remain proposals; zero hardware tests claimed |
| RA-03 | Provenance integrity | Broken/duplicate source references rejected; no fabricated URLs |
| RA-04 | Integrated UI and bridge | Core OfflinePlanner and real BridgeBuilder loaded; approval required; mock-only |
| RA-05 | Reproducible install | Python 3.11-3.14 and packaged inventory accessible on Linux + Windows |
| RA-06 | Safety | No power, firmware, FPGA, motor output or unsafe script execution from assistant text |
| RA-07 | NI 2019 readiness | Windows 32-bit version, toolkit/module, VI Scripting and native M0 evidence |
| RA-08 | Mechanical acceptance | Measured dimensions, secure wheels and vertical frame, tip safety, protected wires |
| RA-09 | Electrical acceptance | Reviewed pin map, current budget, protection, board model and kill switch |
| RA-10 | Motor feedback acceptance | Each real motor and encoder channel tested independently and logged |
| RA-11 | Functional navigation | Measured odometry/pose data, sensor timestamps, risk limits, simulation tests |
| RA-12 | Pick-and-carry acceptance | Verified stationary grip, repeated placement, safe stop, complete supervised mission |

The first **four** requirements are addressed by this upgrade's source changes and tests; the others are **not yet evidenced**. Requirements are not acceptance results.

## 10. Research and source links

- [NI myRIO 2019 toolkit / 32-bit compatibility](https://knowledge.ni.com/KnowledgeArticleDetails?id=kA03q000000wx35CAA&l=en-US) and [NI 2019 myRIO readme](https://www.ni.com/pdf/manuals/375387f.html).
- [NI myRIO-1900 specifications](https://download.ni.com/support/manuals/376047c.pdf).
- [NI VI Scripting wiring objects](https://www.ni.com/docs/en-US/bundle/labview/page/tutorial-wiring-objects-using-vi-scripting.html).
- [Studica motor controllers](https://www.studica.co/controllers) — model/revision must be checked against team's board.
- [ROS 2 Jazzy installation](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html) — Ubuntu 24.04 amd64/arm64 supported.
- [Nav2 first-time robot setup](https://docs.nav2.org/jazzy/configuration_and_development/first_time_robot_setup_guide/).
- [SLAM Toolbox ROS Index](https://index.ros.org/r/slam_toolbox/) — 2D laser-based mapping input requirements.
- Private Drive references are linked in the versioned catalog; **do not copy their original contents, vendor software, VI binaries, internal photos or PDF manuals into Git**.

**Follow the detailed delivery plan:** [ROBOT_ASSISTANT_UPGRADE_ROADMAP.md](ROBOT_ASSISTANT_UPGRADE_ROADMAP.md), [hardware evidence baseline](ROBOT_HARDWARE_BASELINE.md), and [dataset source research](../knowledge/datasets/myrio_labview/README.md).
