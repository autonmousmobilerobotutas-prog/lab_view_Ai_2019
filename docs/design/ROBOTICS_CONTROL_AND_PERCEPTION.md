# Robot control, sensors, vision, manipulation, ROS 2 and autonomy design

**Maturity:** module decomposition and experiment plan. No robot autonomy, closed-loop motor controller, camera calibration or mapping has been demonstrated in this design commit.

## 1. Layered runtime

~~~text
[USER / SUPERVISOR / PROJECT ASSISTANT]
             |        (advice, approval, engineering evidence)
       [MISSION SUPERVISOR]     optional host PC or Pi 5
         /         |         \
   [VISION]  [NAVIGATION]  [OBJECT / TASK PLANNER]
         \         |         /
         [bounded velocity/pose intentions]
                        |
                [transport watchdog]
                        |
      [myRIO RT: safety + deterministic I/O layer]
       |           |              |             |
  [4-motor]   [encoders]       [navX/IR]    [lift/gripper]
       |          [timestamped telemetry]         |
       +-------->  [safe-stop arbitration] <-------+
                      ^
       [physical power/driver inhibit separate from software]
~~~

The **project assistant** is an engineering application, *not* the robot's real-time safety supervisor. AI-generated or retrieved instructions cannot directly drive actuators.

## 2. Lowest-layer modular VI interfaces (planned)

| Module | Inputs | Outputs | Required protections |
| --- | --- | --- | --- |
| Motor I/O | Identified channel, signed bounded command, stop | Direction, enabled state, fault, measured current where fitted | Target pin registry, startup disabled, command expiry |
| Encoder I/O | Real driver port, timestamps, decode mode | Counts, delta counts, angular velocity | Wrap/overflow, sample age, disconnected sensor |
| Chassis kinematics | Verified `r_i`, contact coordinates, traction directions, requested body velocities | Target wheel rates and condition number | Check matrix rank, saturation, sign consistency and mismatch |
| Motion control | Wheel speed targets, feedback, loop period | Bounded PWM/direction, tracking error | Anti-windup, timeout, missed frames, positive disable |
| Ranging / safety | PING/IR reading + sensor model + calibration | Distance, confidence, timestamp, obstacle flag | No valid reading -> conservative stop, not "distance infinite" |
| IMU | navX axis/heading + calibration | Yaw, rate, quality, timestamp | Wrap, drift, magnetic interference, motion state |
| Lift/gripper | Approved state/limits and feedback | Motion state, homing, grip confirmation | Physical end stops, payload current, collision zones, safe grip on power loss |
| Telemetry | State, timestamps, faults, wheel ticks | Log/test record | Monotonic sequence, disconnection handling |

**Important:** a four-wheel omni chassis is only holonomic if the **measured** active traction directions form an appropriate full-rank wheel Jacobian. Do not paste mecanum or differential kinematics without checking wheel type and mounting geometry.

## 3. Navigation stages

### A. Motion and odometry (no LiDAR required to start)

- Label wheel IDs and measure radius, traction vectors, offsets from robot origin, encoder polarity, commanded duty and real velocity under load.
- Log timestamps from myRIO; transform wheel rates to robot-frame `vx,vy,wz`, with non-slip and systematic calibration assumptions disclosed.
- Integrate local odometry `(x,y,yaw)` using measured loop interval and IMU; measure drift and repeatability in a safe arena.
- Add obstacle avoidance using calibrated ultrasonic/IR coverage and **conservative stop** if a crucial sensor is stale, saturated or occluded.
- Record slip, surface type, battery voltage and load so the assistant can explain error sources.

### B. ROS 2 Jazzy + Nav2 readiness

Option 1: **myRIO-only** LabVIEW autonomy via state machines and range/IMU readings for limited environment and simple missions; smallest external dependency but less general mapping.

Option 2: **Development PC** running ROS 2 Jazzy/Nav2 and Webots/Gazebo-class simulations before any purchase; use simulated wheel odometry and sensors, inspect expected `map -> odom -> base_link -> sensor frames` and `nav_msgs/Odometry`.

Option 3: **Raspberry Pi 5 (proposed)** as high-level ROS node while myRIO remains low-level deterministic controller, contingent on **actually acquiring** Pi 5, operating-system/driver availability, stable regulated supply, communication watchdog and measured processor use.

**Source:** [Nav2 Jazzy first-time setup](https://docs.nav2.org/jazzy/configuration_and_development/first_time_robot_setup_guide/), [Nav2 odometry and TF](https://docs.nav2.org/jazzy/configuration_and_development/first_time_robot_setup_guide/odom/setup_robot_localization/), [Nav2 mapping/localization](https://docs.nav2.org/rolling/configuration_and_development/first_time_robot_setup_guide/sensors/mapping_localization/).

### C. SLAM constraints and alternatives

The standard **SLAM Toolbox** approach uses `sensor_msgs/LaserScan` with odometry/TF; the reported kit has navX, ultrasonic/IR and camera but **no confirmed 2D LiDAR** or reliable planar `/scan`. A few ultrasonic/IR ranges do not automatically create a suitable LaserScan. The agent should report this as a **sensor gap**, not claim that Pi 5 alone solves SLAM. Vision-only SLAM or limited waypoint/marker navigation are separate research options, with their own dataset, calibration and compute costs.

Nav2 prerequisites: valid time base, `odom -> base_link` published, `map -> odom` from SLAM/localization when mapping, sensor-to-base transforms, command velocities, collision footprint and controller response. Start in simulation and assert transform continuity and timeout handling before physical motion.

## 4. Camera and ball perception

First resolve the camera model and acquisition route: **LabVIEW Vision/IMAQdx** may need separate NI licenses; a host PC/Pi approach using OpenCV is a free software option only if real camera/OS support and communications are validated.

Proposed pipeline: timestamped capture → camera intrinsic/pose calibration → lighting correction → HSV/color segmentation or learned detector → morphological filtering → contours/size/roundness → ball center (pixels) and confidence → calibrated relative position/depth estimate → target/pickup decision. **A single monocular image cannot uniquely provide full metric depth without geometry or additional assumptions**. Estimate from known ball size/ground plane if measured, or add a verified depth sensing method.

Bench dataset: multiple light levels, shadows, backgrounds, distractor objects, occlusion, different distances and colors. Log target labels, frame IDs, calibration versions, false positives/negatives, repeatability and inference latency. Show confidence, not merely one success screenshot.

## 5. Lift and gripper

The visible upright frame has no verified actuator, travel mechanism or end-effector. The assistant needs to ask/inspect **what mechanism is installed**: vertical carriage/lead screw/belt, articulated arm, or unsupported frame. It must not automatically assume inverse kinematics apply.

For a vertical lift + gripper, plan homing/end stops, force/current limits, expected payload, arm reach, collision envelope, pickup floor height, gripper geometry and object retention on power loss. For a jointed arm, include forward kinematics, torque/gravity analysis, joint limits and verified encoder/servo angle mapping.

Safe sequence: align ball without collision; stop chassis; preposition end-effector; approach at low bounded velocity; close/grip; confirm via available feedback; lift with travel limit; verify retained ball; navigate in low/stable configuration; lower/position; release; verify placement; safe return. Include a timeout/fault branch on every transition.

## 6. Main robot mission state machine

~~~text
INIT -> SELF_TEST -> IDLE -> SEARCH -> DETECT -> APPROACH -> ALIGN
  -> STOP_CHASSIS -> PICK -> VERIFY_GRIP -> CARRY -> NAVIGATE
  -> ALIGN_PLACE -> PLACE -> VERIFY_RELEASE -> RETURN -> IDLE
                         any state -----------------> FAULT_SAFE_STOP
~~~

Transitions must have **preconditions, timeout, safe-state action, observable result, recovery path and failure log**. Model "not found", "object moved", "blocked path", "encoder invalid", "camera unavailable", "grip failed", "communication stale" and "battery low" as distinct faults. No model-generated state transition may bypass a physical interlock.

## 7. Simulation and experiments

- Reconstruct CAD reference geometry in **Fusion 360** only after physical measurements. Export simplified collision and visual meshes for Webots; no license-restricted source meshes in public repo.
- **Webots** project with four-wheel configuration: no scripted strafe unless wheel geometry supports it. Compare simulated vs measured wheel velocities and odometry.
- Scilab/Xcos or Python numerical prototypes for linear algebra, controller tuning and saturation before hardware; no reliance on paid MATLAB license.
- ROS 2 Jazzy in a compatible host OS for Nav2 experiments; Pi 5 is optional later.
- Stage sensors one at a time (wheel encoder → IMU → calibrated ranging → camera), then integrate with timestamp and fault handling.
- Record goal arrival error, average/sustained speed, localization drift, pickup success, false positive detection and emergency-stop reaction with **real measured units**.

## 8. Documentation/agent deliverables

ROS architecture ADR, chosen compute platform ADR, pin/transport interface and timing budget, wheel kinematics notebook, Webots model, URDF/TF tree, sensor/camera calibration checklist, state machine chart, exception matrix, sample telemetry schema, traceable test logs and academic report sections. Every result says *simulated*, *measured on hardware*, *calculated from reference*, or *planned*.
