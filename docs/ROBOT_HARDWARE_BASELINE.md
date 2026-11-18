# Robot physical / software baseline and verified information policy

**Snapshot reviewed:** 2026-11-18  
**Canonical structured record:** [packaged robot inventory](../src/labview_ai/robot/kit_inventory.json).  
**Critical distinction:** This document is a **review of user reports and Drive evidence**. It is not a new physical inspection, a running myRIO session or a verified wiring drawing.

## 1. Physical checkpoint — observed versus reported versus proposed

**Photo/video evidence from 2026-11-04, as documented by the team's existing Drive checkpoint:**

- Rectangular perforated aluminum chassis, **four corner roller/omni-style wheels**, **four visible geared motors** and a tall U-shaped upright structure with crossbar / slender guide rods.
- Loose wiring and cables need route/strain-relief inspection.
- No verified powered motion, encoder feedback, camera stream, actuated gripper or lifting operation.
- The measured footprint, wheel orientation/kinematics, current draw, frame stability and physical actuator are **not established** by this checkpoint.

**Team-reported (not verified installed or electrically checked):** NI myRIO-1900, Studica MXP-MD2, additional VNH5019-driver hardware, encoders, navX-Micro IMU, ultrasonic and IR sensors, USB webcam and external 12 V power.

**Options, not purchases or implemented integrations:** Raspberry Pi 5 companion controller, ROS 2 Jazzy, Nav2, SLAM Toolbox, new gripper mechanism, 2D LiDAR/other scan source. Four-wheel holonomic movement is **not** confirmed merely by omni-style wheel appearance.

The team estimated an approximately 28 × 39 × 41 cm assembly in prior discussions; **these are not independently measured CAD dimensions**. A historical competition document mentions a 600 × 600 × 500 mm envelope. That limit must **not** be assumed for the current assignment without confirming the present brief.

## 2. What the connected Drive actually contains

Key reviews read as part of this upgrade:

1. [Technical breakdown of Studica USB materials](https://drive.google.com/file/d/1U1zs-f3W0T72aL3iSKRpfJEEKgJJMMYK/view).
2. [Full earlier evidence register](https://drive.google.com/file/d/1Rfj4lKvgC5a3s4iZkeReMLHFeLirXFkj/view).
3. [Robot physical-build checkpoint, 2026-11-04](https://docs.google.com/document/d/1O66LeV6Bhctu7GrHO441BVkYBLHAujx0-TFdT_HHoBE/edit).
4. [Robot Project file index](https://drive.google.com/file/d/1sZO-VUSgknRPRM15GmfUVWubCoFDtl1n/view).
5. [myRIO-1900 User Guide](https://drive.google.com/file/d/1lsBP_-xsFaSPJjXLDNz3TqKtQoFK1F30/view).
6. [Studica MD2 adapter datasheet](https://drive.google.com/file/d/1PYLAjU_R5i64aLm-qFuG2-J5JLqNSj5E/view).
7. [navX-Micro datasheet](https://drive.google.com/file/d/1ooY_kYOeSPDyuDpZ8sNVyBLBufIsZSX_/view).
8. [CAD files / robot physical design](https://drive.google.com/drive/folders/1JC5-PJFP_n9inpiIuwUTSHU12-dO55Fa).

The historical 2026-10-09 audit **reported** 424 files, including 118 `.vi`, 39 `.lvproj`, 18 `.ctl`, 2 `.lvlib`, dozens of STEP/STP models, 22 videos and 16 PDFs. It explicitly says the VI binaries were **not executed** in LabVIEW. Treat those numbers as a *past indexed material set*, not the currently imported/validated AI dataset. Its XML project inspection reports:

| Historic LabVIEW project version | Project count | Meaning |
| --- | ---: | --- |
| 2014 | 29 | Predominantly course/exercises |
| 2017 | 9 | myRIO/competition references |
| 2018 | 1 | One newer project |

This **mixed version set** must be duplicated to a safe working folder and checked against LabVIEW **2019 32-bit** and installed vendor dependencies. The old full-robot project reportedly has missing references including motor/servo VIs. Do not promise one-click opening of this bundle.

The historical technical review also flagged **shared/conflicting analog channels AI0/AI1**, which can be assigned to current sensing, Sharp IR or line-sensor functions in the relevant MD2/Studica setup. The actual board's jumpers and channel mapping must be inspected.

## 3. Kit subsystem readiness register

| System | Evidence at checkpoint | Biggest unknown | Next acceptance proof |
| --- | --- | --- | --- |
| Chassis | Assembled aluminum structure observed | Stability, true dimensions | Recorded measurements + unpowered inspection |
| Four-wheel drivetrain | Four wheels and motors observed | Wheel geometry, motor/encoder models | Hand rotation, wiring map, one-motor tests |
| Controller | myRIO-1900 team-reported | Firmware, software, connectivity | NI MAX USB/RT readiness screenshot |
| Motor drivers | MD2 + VNH5019 hardware reported | Exact board count, revision, usable channels | High-resolution PCB label/photo + datasheet match |
| Power | 12 V supply reported | Chemistry, capacity, current, fuse and disconnect | Signed electrical schematic and current budget |
| Odometry/IMU | Encoders + navX team-reported | Wiring, sample rate, direction, drift | Time-stamped test recordings |
| Obstacle sensors | Ultrasonic + IR team-reported | Exact model, pin map and calibration | Measured range table |
| Vision | Webcam team-reported | Camera model, host/myRIO support, NI Vision licensing | Saved frames with calibrated size/position |
| Arm/lift | Upright structure observed | Mechanism, actuator and hard limits | Independent stationary lift/gripper tests |
| ROS 2 / SLAM | Research proposal | Compute, sensors, LaserScan, TF, kinematics | Simulation first, then measured physical data |
| AI VI assistant | Python mock scaffold | Native M0, VI Scripting, packaging | Windows 2019 proof then validated builder |

### Motor controller warning

Studica's MD2 controller literature describes **two VNH5019 motor controller ICs** on a board. That establishes an example board capacity, **not** the team's number of independent safe channels. A separately mentioned "VNH5019 driver" could be a standalone carrier, a driver IC, or a description of an MD2 board. Never assume four independently wired motor outputs until the actual boards, pin ownership and required supplies are verified.

## 4. Mandatory pre-electrical checklist

1. Disconnect battery, USB power and all independent supplies. Identify both ends of every lead.
2. Record motor and encoder model numbers, wheel IDs (FL/FR/RL/RR), shaft rotations and motor output terminals.
3. Photograph both motor driver PCBs, all board labels, jumpers, connectors and the installed myRIO interface.
4. Check supply polarity, battery chemistry, charger compatibility, rated wire/connector currents, upstream protection, fuses and an accessible physical disconnect/emergency-off arrangement.
5. Keep logic vs motor vs servo supply domains separate and validate each return/ground arrangement against official documentation.
6. Confirm low-lying battery location, restraint and tip stability under full arm/lift reach.
7. Test free wheel rotation and clearance; add wire strain relief and guards where needed.
8. Verify target LabVIEW 2019 32-bit, NI Real-Time/myRIO Toolkit compatibility, installed Studica toolkit and FPGA personality **before any firmware/bitfile change**.
9. Establish zero-output startup, explicit safe-stop and communication-loss stop **before motor energization**.
10. With the platform raised and supervised, test **one** motor/encoder at low bounded power only after reviewer approval. Record voltage, current, duty, direction, counts and stopping behavior.

**This checklist is not an electrical signoff** and omits actual pins/values deliberately until board revisions are identified.

## 5. Robotics architecture decisions still open

- **Wheel arrangement:** four omni wheels, likely requires a measured roller/drive-axis Jacobian. Do not substitute mecanum equations blindly.
- **Lift/arm:** photographed upright rods need actuator and end-stop design. A linear lift may require different control than multi-joint inverse kinematics.
- **High-level compute:** myRIO-only behavior first; Pi 5 only if obtained and materially useful for ROS 2 processing.
- **ROS 2:** ROS Jazzy Ubuntu 24.04 arm64 is one documented option for Pi 5. Transport between Pi and myRIO must use an independently verified adapter and watchdog.
- **Mapping:** SLAM Toolbox assumes a proper 2D laser scan stream plus TF and odometry. Current reported sensor set alone does **not** establish this capability.
- **Vision:** a camera model and acquisition path must be verified before promising ball detection or AI-based object pickup.
- **Team constraints:** Current team size is **three**; an older Drive work-package plan was written for **four** students and a *two-motor* minimum-scope robot. Do not present that historic proposal as the present four-motor project plan.

## 6. Status-update procedure

For each change to physical state:
- record date and operator;
- attach a tested result, measured value and reviewer (if truly tested);
- link source docs and physical photos only through secure project storage;
- change a component's `test_status` only when a reviewed TestRun exists;
- create a design-decision note if changing drivetrain, power arrangement, controller interface, robot height or mission.

**No physical acceptance gates have been passed by this software-only GitHub upgrade.**
