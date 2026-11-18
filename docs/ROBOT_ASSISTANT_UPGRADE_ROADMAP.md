# Full-stack Autonomous Robot Project Assistant — delivery roadmap

**Project:** existing `lab_view_Ai_2019` repository; expanding *in place*, preserving its existing LabVIEW and bridge modules.
**Updated:** 2026-11-18.
**Target:** Useful free local robot assistant with actual kit knowledge, planning, diagnostics and documentation support. Runtime hardware and native VI generation remain gated by human validation.

## New detailed design package

The follow-on [full robot and kit agent design package](design/START_HERE.md) provides a measured-first physical layout, Studica motor bracket candidate CAD references, electronic power/pin policies, robotics navigation/perception architecture, proactive assistant answer examples, grounded knowledge pipeline, machine-readable tentative layout and agent-specific implementation prompts with acceptance tests. This is a **design deliverable**, not an assertion that all full-stack functions are implemented.

## What has been implemented in this upgrade branch

- Added a versioned, evidence-linked **whole-robot kit inventory** in `src/labview_ai/robot/kit_inventory.json`.
- Added an offline read-only `labview_ai.robot` component lookup / validation / gap-analysis API and CLI (commands: `status`, `components`, `find`, `gaps`, `subsystems`, `sources`).
- Added unit tests for catalog loading, false test-status prevention, source integrity, and future-hardware labeling.
- **Fixed factory integration**: `labview_ai.core.create_planner()` and `labview_ai.bridge.create_builder()` are now discoverable by the existing UI's `load_ports()`.
- Integrated builder factory explicitly defaults to `backend="mock"` in a private OS application-data workspace. **No native LabVIEW VI exists from this upgrade.**
- Added an integration test to distinguish the *real* planner/bridge objects from the UI's demonstration fallback ports.
- Added a read-only desktop **Robot kit** dialog and independent **Ask robot** action in the UI, without opening a build or executing hardware commands.\n- Added architecture, hardware baseline, and roadmap docs sourced from existing Drive reviews and official NI/Studica/ROS resources.

**Evidence limitation:** The commits and source readback establish that files were pushed. Python test pass/fail results should be reported **only after executing the tests on an environment with the dependencies installed**; repository text alone does not prove runtime success.

## Milestone plan with gates (no invented deadlines)

| Phase | Feature | Member / role | Completion gate |
| --- | --- | --- | --- |
| P0 | **Code integration + test hygiene** | Python lead | Clean clone; correct factory injection; full pytest/Ruff/compileall; mock-only desktop smoke |
| P1 | **Project knowledge + component assistant** | Knowledge/electrical lead | Inventory reflects physical labels and measured quantities; all source links and statuses reviewed |
| P2 | **Evidence and engineering workflows** | QA + entire team | Versioned evidence register, pin map with collision checks, immutable decisions and test records |
| P3 | **LabVIEW 2019 native viability** | LabVIEW lead | Genuine M0 Windows 32-bit scripting proof: create/reopen/run Add VI and capture exact methods |
| P4 | **Safe motor & sensor VI generation** | LabVIEW + electrical | Node allowlist verified against actual Studica subVI signatures; **build-only** tested native VIs |
| P5 | **Mechanical/CAD and kinematics** | Mechanical lead | Measured wheel axes, chassis stability, gripper/lift limits and signed drawings |
| P6 | **Motor drive and sensor bring-up** | Electrical / LabVIEW | Supervised motor/encoder test per channel; sensor calibration; safe-stop test evidence |
| P7 | **ROS 2 simulation/navigation** | Navigation/software | Webots/ROS2 simulation, odometry + TF + watchdog; no physical link before safety signoff |
| P8 | **Vision and manipulation** | Vision / mechanical | Reproducible ball datasets, calibrated detection, stationary pick/place trials |
| P9 | **Mission integration / release** | Whole team | Repeatable autonomous test runs with traceable failure logs, report, logbook and presentation |

**Dependencies:** P0/P1 can be done without NI hardware. P3 requires Windows LabVIEW 2019. P5 precedes drivetrain motion-model approval. P6 requires completed electrical protection. SLAM Toolbox cannot be signed off without a suitable LaserScan sensor stream and odometry/TF chain.

## Detailed work packages for three students

### Member A — Software / assistant / integration

- Own UI integration, local catalog and grounded search, deterministic test helpers, optional local Ollama/RAG adapter.
- Write component query and status pages; expose source links and unknowns without hallucinated pinouts.
- Add offline docs ingestion **only for approved, licensed sources**, with document hashes and references.
- Test Windows/Linux packaging, performance and disconnected-network behavior.
- Deliver: software test report, CLI/UI screenshots and cross-platform run instructions.

### Member B — Embedded / electrical / LabVIEW

- Verify installed LabVIEW 2019 32-bit, myRIO Toolkit, NI MAX, Studica toolkit and compatible FPGA identity.
- Document actual MD2 board(s), VNH5019 devices, battery/current/fuses, emergency-disconnect circuit and encoder wiring.
- Produce a signed safe power schematic and real connector-level pin register.
- Implement supervised myRIO I/O test VIs and native M0 BuilderProbe proof on Windows; no automated robot motion.
- Deliver: version baseline, pin map, safe-stop test, motor/encoder datasets and M0 evidence.

### Member C — Mechanical / navigation / vision / verification

- Confirm wheel type, mounting angles, dimensions, center of mass and vertical-frame stability.
- Own Fusion 360 assembly reference plan, gripper/lift load/limit design and stationary pickup prototype.
- Prepare Webots model and ROS 2 Jazzy navigation scenario; assess available LaserScan/depth sensor requirements.
- Collect camera calibration, ball image dataset and repeatable classification benchmarks.
- Deliver: geometry equations with measured parameters, simulation tests, mechanical test photos and QA release checklist.

**Shared responsibility:** all students review each other's hardware-affecting changes and maintain the dated academic project logbook/report/presentation.

## First practical sprint: acceptance tests

1. **Clean checkout:** create Python 3.12 venv, install `.[ui,dev]` with existing packages allowed by environment.
2. **Code checks:** `python -m pytest -q`, `python -m ruff check .`, `python -m compileall -q src`, `python scripts/doctor.py`.
3. **Local inventory:** `python -m labview_ai.robot status`; `python -m labview_ai.robot find myrio`; `python -m labview_ai.robot gaps`.
4. **UI smoke:** `QT_QPA_PLATFORM=offscreen python -m labview_ai.ui --smoke` on a Linux/CI machine; normal UI launch in desktop environment.
5. **Integration checks:** `load_ports()` reports `labview_ai.core.create_planner()` and `labview_ai.bridge.create_builder()`, never silently falls back to UI demo ports.
6. **Approval test:** unapproved Add build blocked without queued manifest; approved Add returns `mock_only`, with **no .vi**.
7. **Unsafe target test:** attempting myRIO VI plan blocked while target/node mapping unverified.
8. **Provenance test:** changing component to `passed` without a separately validated test record rejected by catalog validator.

Do not update the main README to say a test passed unless one of these commands was actually executed and its output recorded.

## Next software features in order

- **F1 — Engineering session / evidence journal:** independent immutable evidence record model, local filesystem storage, SHA-256 of local attachments, reviewer and timestamp. Unit test content integrity and update/retraction policy.
- **F2 — Electrical pin allocator:** typed input/output ownership, supply-voltage constraints, per-channel collision diagnostics (especially MD2 AI0/AI1 and four-motor channels). **No automatic wiring or energization**.
- **F3 — Cross-format knowledge retrieval:** sanctioned excerpts and verified VI graph metadata, local text index, source authority and freshness display. Preserve licenses and privacy.
- **F4 — Assistant task router:** classify component lookup vs wiring vs LabVIEW vs robotics simulation vs report, and generate a structured result with evidence and caveats.
- **F5 — UI project dashboard:** component filter, risks, tests, source browser, search, review/approval and exportable engineering notes.
- **F6 — Native LabVIEW developer experience:** inspect .lvproj references, annotate subVIs, verified VI Scripting node builder and rollback.
- **F7 — ROS 2 navigation support:** simulation configurations, ROS bridge contract, odometry/TF validation, localization readiness analyzer, network-loss stop policy.
- **F8 — Academic project tools:** report claims → evidence matrix, logbook template, presentation progress sections and change history.

Keep all heavyweight tools behind optional adapters. The standalone component CLI and deterministic core should work without PySide6, ROS 2, LabVIEW, internet or Ollama.

## Current project risks

| Risk | Severity | Mitigation |
| --- | --- | --- |
| Native VI generation unverified | Critical to VI goal | M0 manual proof before any native runner changes |
| 2014/2017/2018 examples vs 2019 toolkit | High | Version audit; copy-only conversion; dependency reports |
| Driver channel/pin ambiguity | High | Board photos, datasheet revision, signed pin allocation |
| 4-wheel kinematics not established | High | Wheel orientation measurements, geometry validation |
| Loose electrical leads / tip stability | High | Unpowered mechanical/electrical checks first |
| High-level ROS stack without suitable mapping sensor | Medium/High | Sensor capability gate and simulation-first design |
| Copyright / privacy of historic Drive files | High | Metadata links only; explicit licensing & access review |
| Team scope too broad for semester | High | Keep P0-P3 as software MVP; robot autonomy incremental |
| LLM invents wiring or success | Critical | Evidence hierarchy, no electrical values without datasheet, human review |

## Documentation rules

Every future technical report/recommendation answers four questions:

1. **What is observed / measured?**
2. **What is only reported, documented or proposed?**
3. **What must be checked before any action involving hardware or native files?**
4. **What reproducible test changes the status?**

Never promote `mock_only` → `completed` or `photo_observed` → `hardware_verified` based solely on a model claim.

## External references

- [NI myRIO Toolkit 2019 compatibility](https://knowledge.ni.com/KnowledgeArticleDetails?id=kA03q000000wx35CAA&l=en-US)
- [NI VI Scripting documentation](https://www.ni.com/docs/en-US/bundle/labview/page/tutorial-wiring-objects-using-vi-scripting.html)
- [Studica Robotics resources](https://www.studica.com/studica-robotics-resources/)
- [ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html)
- [Nav2 first-time setup](https://docs.nav2.org/jazzy/configuration_and_development/first_time_robot_setup_guide/)
- [SLAM Toolbox](https://index.ros.org/r/slam_toolbox/)
- [Drive evidence baseline](ROBOT_HARDWARE_BASELINE.md)
