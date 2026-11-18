# LabVIEW 2019 + NI myRIO dataset source inventory

**Research snapshot:** 2026-11-18  
**Project:** [LabVIEW AI Copilot 2019](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019)  
**Purpose:** Curate possible LabVIEW example VIs, project files and technical references for a **free, offline-first, retrieval-first** assistant that may eventually generate **editable LabVIEW 2019 VIs** through a separately verified native VI Scripting builder.

> **Status: SOURCES DISCOVERED; NO DATASET INGESTED OR MODEL TRAINED.** This directory is a research inventory, **not** a ready-to-train dataset. Linked code has not been downloaded into this repository, parsed, compiled or tested on NI myRIO-1900. No native VI generation has been proven by this inventory. Public availability is **not** evidence of permission to train, redistribute, or bundle files.

This inventory supports the [existing data/knowledge plan](../../../docs/DATA_AND_KNOWLEDGE.md), [architecture](../../../docs/ARCHITECTURE.md), and [LabVIEW 2019 compatibility gates](../../../docs/SETUP_AND_COMPATIBILITY.md). Do not bypass those validation and approval requirements.

## 1. Priority external LabVIEW source repositories

Descriptions reflect project READMEs inspected on 2026-11-18; content-specific or hardware compatibility claims still require local verification.

| ID | Repository | Relevant material | License evidence | Collection / training decision |
| --- | --- | --- | --- | --- |
| GH-01 | [Duss02/PWM-DC-Motor-control-LabView](https://github.com/Duss02/PWM-DC-Motor-control-LabView) | LabVIEW four-DC-motor PWM speed control, PID precision checking, direction input, UART communication | **MIT**, `LICENSE` checked (copyright Michele Dussin, 2024) | **Candidate for license-compliant extraction**; confirm target device, LabVIEW version, VI files and dependencies first |
| GH-02 | [GuillaumeErhard/maRIO---A-remote-controlled-rover-MyRIO-LabView-](https://github.com/GuillaumeErhard/maRIO---A-remote-controlled-rover-MyRIO-LabView-) | LabVIEW rover controlled by NI myRIO / PC over Wi-Fi; motor commands via UART; subVIs and controller-specific adaptation | README invites reuse, but **no standard LICENSE file verified**; earlier characterization as MIT was **incorrect/unverified** | **Documentation/reference only**, not automatically approved for model training, redistribution or packaging; obtain permission/clear terms first |
| GH-03 | [XingzhouDu/ActiveExploration](https://github.com/XingzhouDu/ActiveExploration) | LabVIEW 2019 (19.0f2, 32-bit) image/video processing, decision-making, recording; README identifies myRIO Toolkit 7.0 for experimental setup | **Apache-2.0**, `LICENSE` checked | **Candidate for license-compliant extraction**; significant Vision/MATLAB/MathScript/RT dependencies, and not a pick-and-carry robot template |
| GH-04 | [RBinsonB/LEGO_NXT_myRIO](https://github.com/RBinsonB/LEGO_NXT_myRIO) | LabVIEW + myRIO tutorial for NXT motor with encoder, ultrasonic sensor and touch sensor | **Not verified** | Review-only until permission/license and hardware differences are resolved |
| GH-05 | [TaiwanRobotics/WRO-ARC-2020](https://github.com/TaiwanRobotics/WRO-ARC-2020) | WRO robot, LabVIEW myRIO Software Bundle **2018**, simulated mecanum robot reference, motion/robot integration ideas | **Not verified** | Review-only until permission/license; explicitly **2018**, so never assume LabVIEW 2019 compatibility |

### Source-specific cautions

- **GH-01:** The README documents four motors, PWM, PID and UART; **myRIO use and precise VI graph compatibility are not yet independently established**.
- **GH-02:** Its motor driver uses a different UART command interface (MD49); do **not** map wiring or commands directly to the team's Studica MXP-MD2 or VNH5019.
- **GH-03:** Includes specialized microscopy/medical robotics software. LabVIEW 2019 alignment is useful for syntax and vision workflow research, **not** evidence the VIs will run unchanged on myRIO-1900.
- **GH-04:** NXT-specific electrical connections must not be copied to Studica motors or sensors.
- **GH-05:** The team's four-omni-wheel geometry and wheel kinematics must be validated separately; a simulated mecanum example is not proof of compatibility.

**Training-license policy:** Retain author and source attribution, preserve license/NOTICE obligations, and review any bundled subdependencies or data individually. MIT and Apache-2.0 may permit many code uses subject to their terms; the permissive license **does not establish** hardware safety, LabVIEW 2019 compatibility or ownership of linked third-party assets. For unknown licensing, **do not put code into training corpora** without permission or a documented legal basis.

## 2. NI educational sources — learn from, but check usage terms

| ID | NI reference | Expected topics | Access / rights |
| --- | --- | --- | --- |
| NI-01 | [NI myRIO Project Essentials Guide](https://education.ni.com/teach/resources/92/ni-myrio-project-essentials-guide) | Collection of 39 project labs: motor control, sensors, servos, encoder, webcam and foundational I/O | Official teaching material; review NI license/terms before copying or training |
| NI-02 | [Motor Adapter for NI myRIO and Geared Motor](https://education.ni.com/teach/resources/53/motor-adapter-for-ni-myrio-and-geared-motor) | Motor controller, H-bridge, PWM, encoder | [NI ZIP candidate](https://download.ni.com/support/acadcw/Proj_Ess_Guide/MotorAdapterforNImyRIOandGearedMotor.zip); **archive contents not yet inspected** |
| NI-03 | [Webcam](https://education.ni.com/teach/resources/95/webcam) | Camera setup and image acquisition | [NI ZIP candidate](https://download.ni.com/support/acadcw/Proj_Ess_Guide/Webcam.zip); **archive contents not yet inspected** |
| NI-04 | [LabVIEW VI Scripting](https://www.ni.com/en/support/downloads/tools-network/download.labview-vi-scripting.html) | Native VI construction/inspection mechanism, *not a dataset* | Must independently prove the exact API operations under LabVIEW 2019 32-bit |

**Do not commit NI manuals, toolkit binaries, Example Finder VIs or NI ZIP contents to this repository merely because they are downloadable.** Keep licensed software and restricted manuals outside Git; index permitted links or locally approved excerpts instead. Check each specific file's rights first.

## 3. Existing team Drive references

The following are **references in the connected team Drive**, not files imported into this repository:

| ID | Resource | Possible use | Status |
| --- | --- | --- | --- |
| DR-01 | [World Skills Collection — myRIO Interfacing.pdf](https://drive.google.com/file/d/158GCrSQQYNi3EngCWOSfgq2wvg2xV4F0/view) | myRIO/Studica I/O documentation | Located |
| DR-02 | [Sample VIs folder](https://drive.google.com/drive/folders/1m78rKAJq4I1DghQHUeBH5CeSA29M8juQ) | Line-follower/example references | Folder located; contained line-follower documentation, **not verified executable VI data** |
| DR-03 | [Motor Adapter & DC Gear Motor.vi](https://drive.google.com/file/d/14jsoT6n_YSGsCPGmgF6vTNf2iyHYZMku/view) | Motor-control candidate | Linked from existing project data notes; direct file not re-verified in this research pass |
| DR-04 | [Basic Motor Drive.vi](https://drive.google.com/file/d/1CtolMTEV2dV46X0VK3l5OhRpSh0ApuML/view) | Basic motor candidate | Linked from existing project data notes; direct file not re-verified |
| DR-05 | [NavX Zero Robot.vi](https://drive.google.com/file/d/1KbCDnTHxff7q_nOYti5tAWKDzMONxZj5/view) | navX-Micro IMU candidate | Linked from existing project data notes; direct file not re-verified |
| DR-06 | [Proximity Alert.vi](https://drive.google.com/file/d/1yEXG5tyRqPzoAcpljRoSu6ShrIHAjBQl/view) | Sensor/obstacle behavior candidate | Linked from existing project data notes; direct file not re-verified |

Do not export a private team's Drive materials to public storage or third-party models by default. This repository is currently private; even so, respect Drive permissions and copyright. Access links are not the contents of a training dataset.

## 4. Potential VI inspection/extraction tools

| Tool | Link | Intended use | Important boundary |
| --- | --- | --- | --- |
| OpenLV | [hafshari/OpenLV](https://github.com/hafshari/OpenLV) | VI Scripting-based textual/AST representation of diagrams | Requires environment-specific testing; inspect extraction correctness and license |
| lvkit | [pragmatest-dev/lvkit](https://github.com/pragmatest-dev/lvkit) | Read-only graph inspection, block-diagram render, diff and dependency analysis | **Reader only; cannot author native VIs**. Test coverage for LabVIEW 2019 files |
| LabVIEW VI Scripting | [NI download](https://www.ni.com/en/support/downloads/tools-network/download.labview-vi-scripting.html) | LabVIEW-native graph inspection and ultimately allowlisted native builder | Exact LabVIEW 2019 environment and methods must pass Windows M0 proof |

Do not conflate a parser's diagram reconstruction or a mock JSON job with a native, editable, validated LabVIEW 2019 `.vi` file.

## 5. Suggested local dataset organization — proposed, not yet created

Keep third-party downloads, private documents, generated binary artifacts, indices and licensed inputs **outside Git** (and ensure local paths are ignored by Git). This repository folder stores **research metadata only**.

```text
knowledge/datasets/myrio_labview/
  README.md                         # this source register; tracked in Git

<local-only, ignored workspace>/
  raw/                              # approved source downloads, immutable snapshots
  extracted/                        # AST / nodes / edges / metadata
  reviewed/                         # manually checked examples and annotations
  approved-registry/                # allowlisted validated operations only
  indexes/                          # local search / embedding data
  eval/                             # held-out prompts and acceptance checks
```

Use the existing repository's `docs/DATA_AND_KNOWLEDGE.md` policies and ignored data locations; **do not create an unignored raw-data folder in the repository**.

### Proposed per-example metadata

```json
{
  "example_id": "pending-review",
  "source_id": "GH-01",
  "source_url": "https://github.com/Duss02/PWM-DC-Motor-control-LabView",
  "source_revision": "PIN_EXACT_COMMIT_BEFORE_INGESTION",
  "relative_vi_path": "TO_BE_DISCOVERED",
  "sha256": "TO_BE_CALCULATED",
  "license": "MIT",
  "license_evidence": "source repository LICENSE",
  "labview_version": "UNVERIFIED",
  "target": "UNVERIFIED",
  "dependencies": [],
  "subsystem": "motor_control",
  "prompt": "Describe intended motor-control behavior after reviewing the VI",
  "validated_graph_spec": null,
  "review_status": "discovered",
  "native_vi_verified": false,
  "hardware_verified": false
}
```

This is a **schema illustration only**, not an extracted or training-ready example. Do not invent VI nodes, wires, connector types, version compatibility or training labels.

## 6. End-to-end collection and validation gates

1. **Acquire only permitted sources:** check the original repository's license and individual file ownership; pin exact source commits and preserve original license/NOTICE files where required.
2. **Inventory actual binaries:** list relative paths ending in `.vi`, `.ctl`, `.lvproj`, `.lvlib`; capture file hashes, versions, system target, dependencies and context.
3. **Parse and inspect offline:** trial read-only tooling on copies; compare outputs with native LabVIEW 2019 when available. Record unreadable or unsupported VIs as failures rather than silently accepting them.
4. **Create grounded prompt-to-graph pairs:** derive behavior from inspected code and documentation, manually label the prompt, nodes, typed terminals, edges, dataflow and target.
5. **Review and verify:** enforce schema validation, unique IDs, wire-compatibility checks, approved palette/VI definitions, build/reopen verification for native LabVIEW and documented hardware test where applicable.
6. **Separate uses:** documentation/RAG references can be less trusted than an executable allowlist; only independently approved entries enter a future builder's node registry. A fine-tuning corpus requires its **own** license and quality review.
7. **Evaluate using held-out cases:** test Add VI, timed loop, PWM planning, encoder math, sensor alert, UART framing, plus invalid wiring and safety refusals. Verify LabVIEW 2019 32-bit and required module/toolkit dependencies separately.
8. **Keep robot safe:** never auto-run generated VIs on myRIO or energize motors. Lab/teacher review and wheels-off-ground tests precede hardware validation.

### Focus order for the team's pick-and-carry robot

1. **Motors / drivetrain:** four corner motors, PWM, direction, MXP-MD2/VNH5019 interface and four-wheel kinematics.
2. **Encoders / control:** quadrature counts, speed estimation, PID, loop timing.
3. **Safety / sensors:** IR, ultrasonic obstacle detection, safe stop.
4. **Navigation:** navX-Micro IMU, odometry and potential ROS2 boundary.
5. **Vision:** webcam acquisition, color/object localization.
6. **Lift / arm:** servos, actuator limits, homing and pick/place states.
7. **Communication:** myRIO-to-host protocols and fault handling.

**Inclusion acceptance:** independently supported ownership/license + exact bytes/hashes + verified VI structure + explicit version/target + schema correctness + human review. Hardware verification is a separate, stronger state.

## 7. Immediate implementation backlog

- [x] Discover GitHub repositories and identify relevant materials.
- [x] Verify source repository MIT license for GH-01 and Apache-2.0 for GH-03.
- [x] Correct GH-02 licensing: no standard LICENSE verified.
- [x] Identify NI project-learning pages and candidate download URLs.
- [x] Locate team Drive references without copying private files.
- [ ] Pin full source commit SHAs and review all dependency licenses.
- [ ] Download **permitted** assets into a private, ignored local workspace.
- [ ] Verify actual VI/project file counts and LabVIEW versions.
- [ ] Test VI-to-graph extraction with reproducible tests.
- [ ] Annotate real supervised examples; evaluate retrieval-first assistant.
- [ ] Run Windows LabVIEW 2019 native-builder M0 proof.
- [ ] Decide whether any fine-tuning adds value after retrieval-based evaluation.

## Key distinction

- **This README:** catalog and action plan, version-controlled.
- **A dataset:** approved, parsed and labeled examples, **not created here**.
- **A trained model:** not created here; this project stays **free/offline-first** and favors RAG over model fine-tuning.
- **A verified working VI:** only a native LabVIEW build + reopen/validation workflow can establish it.
