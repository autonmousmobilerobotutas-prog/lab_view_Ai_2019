# Full-robot assistant design package — START HERE

**Design baseline:** 2026-11-18 | **Intended audience:** software agents, mechanical/electrical developers, three student engineers, supervisor.
**Purpose:** Build one **proactive, evidence-grounded assistant for the entire pick-and-carry robot and Studica kit**, with the existing LabVIEW VI Copilot as one specialist capability. This is a design specification, not a declaration that the whole robot or assistant has been implemented.

## Read in order

1. [Current physical/Drive evidence](../ROBOT_HARDWARE_BASELINE.md) and [existing full-stack architecture](../FULL_STACK_ROBOT_ASSISTANT.md).
2. [Physical CAD / motor bracket / placement plan](PHYSICAL_CAD_AND_PLACEMENT.md).
3. [Electrical power, driver and I/O design](ELECTRICAL_POWER_AND_IO.md).
4. [Robot control, perception, autonomy and simulation](ROBOTICS_CONTROL_AND_PERCEPTION.md).
5. [Assistant user experience and proactive reasoning behavior](ASSISTANT_BEHAVIOR_AND_UX.md).
6. [Knowledge/RAG contracts and permissions](KNOWLEDGE_AND_EVIDENCE_PIPELINE.md).
7. [Verification criteria and scenarios](TEST_MATRIX.md).
8. [Lead/agent execution plan](../agents/FULL_STACK_IMPLEMENTATION_AGENTS.md) and [actionable GitHub issue board](../agents/FULL_ROBOT_ISSUE_BOARD.md).

The machine-readable proposal is at [design/robot/layout_concept.v1.json](../../design/robot/layout_concept.v1.json). It describes **conceptual regions and dependencies only**, not measured positions or approved manufacturing drawings. The first hardware agent task is to replace unknown measurements with actual measurements and reviewed evidence.

## Full scope (do not narrow this to VI generation)

| System | Kit/components in scope | Assistant must support |
| --- | --- | --- |
| Mechanical | Studica channels/frames, nuts/fasteners, motor mounts, bearings/hubs, four omni-style wheel assemblies, gantry and vertical rods | Inventory, CAD links, motor bracket matching, placement, alignment, center of mass, deflection, collision, printable accessory limitations |
| Electrical | 12 V source, wiring, fuse/kill disconnect, MD2/VNH5019, power distribution, servo supplies | Datasheet-bound voltage/current/pin checks, schematic review, short/conflict detection, safe bench-test steps |
| Control | NI myRIO-1900, LabVIEW 2019 (32-bit target), Studica toolkit, FPGA personality, motors, encoders | Version/dependency checker, VI examples, deterministic motor/sensor programming guidance and explicit no-auto-deploy safety |
| Navigation | navX Micro, IR and ultrasonic sensing, encoders, wheel odometry, ROS 2 Jazzy/Nav2/SLAM Toolbox option | Kinematics choice, calibration, odometry/TF tests, simulation scenarios, missing sensor identification |
| Perception | Webcam, camera mounts, ball/color images and object pose | Acquisition path, calibration checklist, benchmark dataset, failure-case explanations |
| Manipulation | Upright assembly, lift actuator not identified, servo options, gripper/end effector | Mechanism options, motion limits, payload/stability calculation, pick/carry/place state machines |
| Computation | myRIO RT/FPGA, optional Raspberry Pi 5, student PC | Communication interface, watchdog design, processing budget, software compatibility and safety boundary |
| Project engineering | Report, logbook, interim/final slides, BOM, tests, GitHub, Drive and CAD | Task planning, evidence/claim traceability, change requests, review-ready reports, exact state of implementation |

## Two operating worlds

**A. Engineering companion (software)** — can reason, summarize, calculate from confirmed inputs, retrieve licensed/permitted references and suggest next tests. A future agent may *prepare* a CAD plan, VI specification or ROS config, but must label its output as a proposal.

**B. Physical robot (experimental hardware)** — cannot be assumed connected, calibrated or safe. Any motor motion, FPGA flash, hardware modification, battery connection or deployment requires independent human review and supervised procedures. An assistant suggestion **never** authorizes actuator power.

## User intent model

On *every* question classify into one or more domains: inventory; mechanism; electrical; myRIO/LabVIEW; navigation; vision; gripper; autonomy; simulation; debugging; documentation; project status. Preserve cross-links: a user asking "where should the MD2 be placed?" needs placement **and** power cable, thermal clearance, MXP accessibility, fuse/disconnect, wheel clearance and source uncertainty.

Use these status levels in content and UI:
- **OBSERVED:** physically visible in a cited dated photo/video, not necessarily operative.
- **REPORTED:** team says hardware exists; model/revision may not be checked.
- **DOCUMENTED:** a manual or source gives a specification for a named part.
- **PROPOSED:** design recommendation not selected or built.
- **TESTED:** measured with method, date, device/version, values and reviewer.
- **VERIFIED:** acceptance record has passed a specific gate; never inferred from text.

## Required answer output (not a rigid repeated list)

A short direct answer; **what we know**; **recommended design with reasons and alternatives**; **exact dependency/compatibility checks**; **hazards or practical tradeoffs**; **next measurable action**; citations/source IDs; and a confidence / review-needed flag. Ask one question only when physical action or engineering accuracy genuinely cannot proceed without it; otherwise supply a safe conceptual recommendation and explicitly mark unknowns.

## Important source facts

Historical Drive review found 424 source files including 118 binary VIs and 39 LV project files; **none was executed** in that historical audit. Old reference project versions include LabVIEW 2014, 2017 and 2018. The 2026-11-04 checkpoint shows four visible motors and four omni-style wheels on a chassis, but no verified powered motion or gripper function. Data from the historic *two-motor, four-student* semester proposal is NOT the actual scope of this four-motor, three-student project.

This repository currently has a partially integrated, **MOCK_ONLY** VI bridge and read-only kit assistant on its parent feature branch. This package designs the next stages; do not claim all future sections are developed.

## Release gates

1. **D0 — design handoff:** complete scope, source links, layout constraints, machine-readable scenario inputs and agent tasks; reviewed for safety.
2. **S1 — knowledge assistant:** catalog and supported document retrieval, source groundings, no invented voltage/pin assertions, offline tests.
3. **M1 — mechanical:** measured assembly + CAD geometry + reviewed motor mounts / wheel orientation / stability.
4. **E1 — electrical:** reviewed actual driver count, source voltage/current budget, connector pin assignments, fuse/disconnect/strain relief.
5. **L1 — NI:** real LabVIEW 2019 32-bit / myRIO and VI Scripting M0 proof; native VI build only after proof.
6. **R1 — robot function:** each motor/encoder, sensors, lift/grip, odometry, camera and state machine checked with recorded acceptance.
7. **A1 — autonomy:** repeated supervised mission with logs, limits, faults and stop testing.

Never collapse gates; a documentation commit is D0 progress, not robot operation.
