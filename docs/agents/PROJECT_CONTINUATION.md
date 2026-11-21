# Project continuation

## Current checkpoint — Milestone 7D autonomous C++ mission

- Branch `feat/milestone-7d-cpp-mission` targets
  [PR #40](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/40)
  at `6ef5295`. Build `cpp/`, set `LABVIEW_AI_CPP_MISSION` to the absolute
  `robot_cpp_mission.exe` path on Windows, start the source app with
  `--skip-probe`, and open **Autonomous Mission Simulation**.
  [Mission workflow, ownership, transitions and protocol](../../cpp/MISSION.md).
- A single C++ worker owns the 50 ms virtual clock, pose, scene and mission
  state. It reuses the existing wheel controller, RGB detector and lift/jaw
  model. Planning uses the pixel-derived position and odometry. The virtual
  contact model owns object attachment. It feeds current object position and
  elevation to the renderer. Chassis updates are committed only after a
  successful manipulation pose check.
- In the Windows Qt demo, **Start Autonomous Mission** completed red-ball
  pickup, confirmed the grasp, routed the payload around the obstacle, and
  released it onto the floor. **COMPLETED** occurred at **480 ticks
  (24.00 simulated seconds)**. The target landed at **(5.193, 1.445, 0.130) m**.
  Its center was **16.3 mm** from the destination against a **100 mm**
  tolerance. The evidence records 122 trajectory samples and three accepted
  metric observations. The blue distractor remained in place.
- A second Windows Qt run staged temporary camera occlusion. It showed
  three bounded recovery transitions and completed at **495 ticks
  (24.75 simulated seconds)** with the same placement error. Native C++ tests
  also cover blue selection, deterministic replay, no target, bearing-only
  and stale observations, ambiguous targets, blocked pickup and delivery,
  navigation timeout, misalignment, failed grasp, lost payload, invalid
  delivery, failed release, end-stop fault, stop and explicit held-state reset.
  Python/Qt tests exercise the native process, stale commands, protocol
  validation, scenario persistence, worker exit and watchdog recovery.
- Windows and Ubuntu 26.04 under WSL2 built with Clang 22.1.8 through
  Zig 0.17.1 and CMake 4.4.5. Both passed CTest **4/4**. The focused
  Windows Python/Qt checks passed **35/35**, and the full Windows suite
  exited cleanly with **478 passed, 5 skipped**. Ruff, compileall, doctor,
  and the native Windows source desktop smoke check passed.
- Evidence stayed outside Git in the local Codex workspace under
  `mission-7d-evidence/`. Files include `mission-evidence.json`,
  `occlusion-recovery-evidence.json`, and three Windows Qt screenshots.
- Fixed hypothetical camera calibration, planar floor, static obstacles and
  simplified payload clearance define this simulation. Target observations
  expire after 0.40 virtual seconds and are refreshed before grasp. The
  desktop shows the last accepted pickup estimate with its age while the
  payload moves. The mission uses no device interfaces.

### Next checkpoint

Review and integrate the stacked branches, check Windows source and
distribution readiness, and verify the NI ARMv7 SDK/runtime match offline.
Hardware commissioning, real calibration, and the physical safety circuit
remain separate verification work.

## Previous checkpoint — Milestone 7C C++ manipulation simulation

- Branch `feat/milestone-7c-cpp-manipulation` targets
  [PR #39](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/39)
  at `57d7606`. Build `cpp/` and set `LABVIEW_AI_CPP_MANIPULATION` to
  the absolute path of `robot_cpp_manipulation.exe` on Windows. Open
  **Manipulation Simulation** in the source desktop app.
  [Workflow, model, and protocol](../../cpp/MANIPULATION.md).
- The C++ driver evolves lift and jaws at 50 ms per virtual tick. It checks
  lift travel, speed and acceleration, jaw span, stationary chassis feedback,
  object alignment, collision envelopes, and commanded state before grasp.
  A held payload follows the chassis and tool transform. Release lowers the
  payload to supported floor contact before opening. Stop latches with the
  attachment retained. The desktop shows actual simulated feedback and logs
  transitions, with separate hypothetical setup save/import/export.
- **Windows source desktop demo A:** Homed at 0.000 m, opened to 0.320 m,
  attached ball #1 at 4.15 virtual s, and reached the 0.400 m lift target
  at 6.10 s. The payload center rose to 0.500 m and moved from X 0.700 m to
  0.839 m after six C++ navigation steps. Stop preserved the grasp. Reset
  and release placed the ball at (0.839, 1.230, 0.130) m at 8.70 virtual s.
- **Demos B and C:** The out-of-reach ball remained unattached at its
  original position. A 1.000 m target was rejected against 0.650 m travel
  with the lift still at 0.300 m. An injected missing lower end stop
  faulted at 1.70 virtual s with zero lift velocity. Screenshots and the
  actual C++/Qt snapshots were saved outside Git.
- Build and CTest verification used Clang 22.1.8 via Zig 0.17.1 and CMake
  4.4.5 on Windows and Ubuntu 26.04 under WSL2. CTest passed **3/3** on
  both platforms. The focused Python/Qt run
  passed **29/29**, including process exit and timeout recovery, scenario
  persistence, and existing navigation and vision integration.
  The full Windows Python suite exited cleanly with **472 passed, 5 skipped**.
  Ruff, compileall, doctor and the Windows source desktop smoke test passed.
- Simulated geometry, mass limit, compliant jaw contact, and box and floor
  collision envelopes are planning hypotheses. They do not establish
  physical load capacity, fastener strength, power-loss retention, or
  emergency-stop performance. Hardware later requires measured dimensions,
  stroke and end-stop feedback, gripper limits, payload tests, and independent
  safety validation. LabVIEW M0 and NI ARMv7 deployment remain blocked.

### Next milestone — 7D

Compose the vision, navigation, and manipulation simulations. Reject stale
or uncertain observations, validate a candidate approach pose with the
navigation planner, and require stationary chassis feedback and confirmed
attachment before carry. Add deterministic coverage for lost detections,
unreachable poses, blocked placement, failed release, and stop/recovery.

## Previous checkpoint — Milestone 7B C++ vision simulation

- Branch `feat/milestone-7b-cpp-vision` targets
  [PR #38](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/38)
  at `c60b217`. Build `cpp/` and set `LABVIEW_AI_CPP_VISION` to the absolute
  path of `robot_cpp_vision.exe` on Windows. Open **Vision Simulation** in
  the source desktop app. [Build, camera model, and workflow](../../cpp/VISION.md).
- The local C++ worker renders an RGB scene from the virtual navigation pose,
  then applies color thresholding and connected-component filtering to the
  pixels. Scene ground truth is separate. Position uses the simulated
  odometry pose, virtual camera intrinsics and mount, and an explicit known
  center-height plane. Conditions that invalidate metric projection leave
  a bearing-only observation. The map preview adds a marker without
  commanding movement or changing the route.
- In the 320 × 200 Windows desktop demo, the detector found **2/2 visible red
  balls** with centroid errors of **0.20 and 0.22 px** and XY errors of
  **4.2 and 5.8 mm** against the virtual reference. It reported zero detections
  after full occlusion and zero false positives in the blue-ball test with
  red selected. After six C++ virtual steps to X 0.839 m, bearings changed from
  −10.24°/13.12° to −14.53°/9.49°. One visible capture rendered in 4.90 ms
  and detected in 0.13 ms. These observations are simulated. Qt workspace
  screenshots and `verification.json` were saved outside Git.
- Windows and Ubuntu 26.04 under WSL2 built with Clang 22.1.8 via Zig 0.17.1
  and CMake 4.4.5. Both CTest runs passed **2/2**. The tests cover clipping,
  multiple balls, color/shape rejection, partial and complete occlusion,
  noise, calibration transforms and invalid frames. The Qt tests exercise
  persistence, process recovery, and preview without navigation commands.
  The focused Windows run passed **22/22** and the full suite passed
  **465, 5 skipped**, both with clean process exits. The pre-existing
  navigation watchdog test now drains Qt deferred deletion during teardown.
  Ruff, compileall, doctor, and the Windows source desktop smoke test passed.
- The sensor dashboard still treats the physical webcam as unverified.
  Only the synthetic camera source runs. Real-camera work requires a
  verified device and capture stack, measured intrinsics and mounting
  pose, synchronized timestamps and labeled evaluation images. Same-color
  clutter, partial occlusion and pose errors can bias observations.
  LabVIEW M0 and the NI ARMv7 target build remain blocked.

### Next milestones

1. **7C:** Implement C++ simulated lift/gripper sequencing with travel
   limits, held-object state, recovery, and tests for grasp failure.
2. **7D:** Compose perception, navigation and manipulation into a deterministic
   simulated pick-and-carry mission. Cover lost detections, stale observations,
   blocked routes, and failed grasps.

## Previous checkpoint — Milestone 7A-C++ portable robotics core

- Branch `feat/milestone-7a-cpp-robotics-core` targets the
  [PR #37 branch](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/37)
  from commit `1423848`. Build `cpp/` with CMake and run CTest. Set
  `LABVIEW_AI_CPP_SIM` to the absolute path of `robot_cpp_sim.exe` on Windows
  and launch the source app with `--skip-probe`. Select **Navigation
  Simulation → Drive → C++ local process**. [Build and protocol reference](../../cpp/README.md).
- The worker executes inverse and forward omni kinematics, 50 ms pose
  integration, encoder odometry, constrained motion, waypoint tracking
  and collision/fault stops. Python still plans the grid route and
  stores the scenario. Its existing simulation backend stays selectable.
  The C++ worker's default 80 rad/s² virtual acceleration limit reached
  **2/2 waypoints in 337 ticks (16.85 simulated seconds)**. Parity mode
  disables that limit and matches Python's 334 ticks, encoder counts
  and pose within the documented tolerances.
- Windows and Ubuntu 26.04 x86_64 under WSL2 both built with Clang
  22.1.8 through Zig 0.17.1, CMake 4.4.5 and Ninja. Configure with
  `cmake -S cpp -B build/cpp -G Ninja -DCMAKE_BUILD_TYPE=Release` from a
  shell with a C++17 toolchain. For Zig supply `zig;c++` as the compiler
  and wrappers for `zig ar` and `zig ranlib`. Both
  `cmake --build` runs and both `ctest --test-dir <build> --output-on-failure`
  runs passed **1/1**. The Windows Python suite passed **458, 5 skipped**.
  Focused navigation tests passed **15/15**, including native Qt
  C++ stepping, routing, recovery from a worker exit, and reply timeout.
  Ruff, compileall, doctor and the Windows desktop smoke test passed.
- The local `scripts/check_myrio_cpp.py` returned **BLOCKED**. No NI ARMv7
  compiler or matching Cortex-A9 sysroot was located. Exact target package
  versions, glibc/libstdc++ ABI, NI-RIO and C Support evidence, and the
  matching FPGA personality header remain open for future I/O. The
  myRIO adapter is disabled. The desktop used local simulation only.
  [NI target readiness and sources](../../cpp/MYRIO_READINESS.md).

### Next milestones

1. **7B:** Virtual camera and deterministic ball/object detection. Exercise
   occlusion, missing detections and the image-to-world transform.
2. **7C:** C++ lift/gripper and pick-and-carry state machines. Simulate
   travel limits, failed grasps and safe stops.
3. **7D:** Compose the virtual perception, navigation and manipulation
   systems. Verify the complete mission and deterministic recovery.
4. **7E:** Verify the matching NI ARMv7 SDK and runtime before an offline
   target build. Plan supervised hardware work after the robot is available.

## Previous checkpoint — Milestone 7A navigation simulation

- Branch `feat/milestone-7a-navigation-simulator` builds on [PR #36](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/36) at `64733af`.
- Open **Navigation Simulation → Drive** and select **Run waypoints**.
  The built-in scenario uses hypothetical FL/FR/RL/RR omni-wheel geometry
  and two waypoints. The map supports clicking in waypoints, a start pose,
  or a rectangular obstacle. Edit exact arena dimensions, obstacles and
  waypoint order on **Arena and waypoints**. **Reset pose** starts a fresh
  run. The Drive tab also supports explicit 50 ms body-twist steps.
- The no-slip conventional omni model projects body velocity onto each
  wheel's positive traction direction. Rank and observable axes are
  checked before simulation. A common rate cap preserves the body-twist
  direction. Wheel angle integration and encoder quantization use fixed
  50 ms steps. Optional deterministic encoder bias exposes odometry error.
  Cyan is simulation ground truth. Amber is estimated encoder odometry.
  The path follower uses the estimate. [Modern Robotics, §13.2](https://modernrobotics.northwestern.edu/nu-gm-book-resource/13-2-omnidirectional-wheeled-mobile-robots-part-1-of-2/).
- Routing uses a 0.15 m search grid and checks continuous segments against
  conservative inflated rectangular obstacles and walls. Narrow passages
  can be rejected by the grid or conservative clearance. Collision, invalid
  geometry, blocked routes, and tracking timeout report distinct failures.
  The virtual footprint is intentionally conservative and uses no slip,
  actuator-dynamics or physical sensor model.
- **Save virtual setup** stores local configuration between launches.
  **Export/Open scenario** transfers hypothetical setup JSON. Wheel IDs
  `SIM-W-FL` through `SIM-W-RR` and corresponding `SIM-M-*` link by
  corner to read-only Mechanical and Electrical Engineering labels.
  No configuration or result is written to those physical records.
- **Identity and measurements → Stage future wheel measurement JSON**
  validates a separate preview using schema `robot-wheel-measurements/v1`,
  `units: "mm"`, top-level `source`, and four `wheels` entries with
  `slot`, `x_mm`, `y_mm`, `radius_mm`, `traction_deg`, and `evidence`.
  Importing a preview does not apply physical values to the simulation.
- Native Windows Qt exercised routing, map display and local save/reopen.
  The default run reached 2/2 waypoints after 334 accepted ticks (16.70 s
  of simulated time). The physical robot was unavailable, and no controller
  connection or actuator operation was used. LabVIEW M0 remains blocked.
- Windows validation: **450 passed, 5 existing symlink-permission skips**.
  All 18 focused tests passed. The final Windows Qt check verified the map
  layout at 1024 × 640 and scenario JSON export/import. Ruff, compileall,
  doctor and the diff check passed.

### Next software-only milestones

1. **7B:** Add a virtual camera frame model and deterministic ball/object
   detection tests with known projection, occlusion and detection failures.
2. **7C:** Model virtual lift, gripper and payload state with bounded travel,
   simulated end stops and failed-grasp cases.
3. **7D:** Compose perception, navigation and manipulation into a
   deterministic pick-and-carry mission with stop/recovery scenarios.

Physical validation is a separate milestone for when the robot is available.

## Previous checkpoint — Milestone 6B mechanical engineering

- Branch `feat/milestone-6b-mechanical-engineering` builds on [PR #35](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/35) at `c002453`.
- In the Windows source app, open **Mechanical Engineering → Assembly**.
  Choose a component and import an authorized local STEP, STL or triangulated
  OBJ. Record file source and permission. Declare mesh units for STL/OBJ.
  STEP is converted to millimeters by Open Cascade. The component tree selects,
  highlights, hides and removes local references. Apply a translation in mm
  and fixed-axis X/Y/Z rotations in degrees. Save local references, hashes,
  placements, measurements and review records. The assembly reopens from these
  settings and checks the source hashes again.
- Native Windows Qt verified `62534.STEP` (11,208 triangles) and
  `62688 DC Motor.stp` (1,664 triangles). The 62534 reference reloaded at
  `X = 45 mm` with `Rz = 90°`. The deliberately separated two-reference
  test reloaded with a **115.603 mm bounding-box gap**. These test poses
  carry no installed fit meaning. The 62534 tessellated extents were
  **64.000 × 45.338 × 41.529 mm**. The private test data and rendered
  preview stayed outside Git.
- **Review** highlights possible AABB overlap, contact between boxes, or a
  lower bound on distance between separated boxes. It does not solve contact
  between solids or full swept volumes. Measurements carry separate Measured
  or Reference basis and evidence. A named inspection stage becomes stale
  when the pose, measurements, local content or linked motor labels change.
- **Four wheel mounts** records motor/bracket models, wheel centers/radii,
  shaft axes, roller directions, hub/shaft dimensions, fastener/hole
  information and frame/cable/tool clearance. It compares motor labels with
  Electrical Engineering. **Measurements and lift** records guide alignment
  and clearances. **Mass and stability** uses cited masses and floor contacts
  to compute the static center of mass and signed support-edge margin for
  one complete load case.
- **Physical mechanical approval pending.** The chassis envelope remains a
  reported estimate. Needed evidence includes actual bracket/fastener
  dimensions, wheel traction directions and contacts, lift/guide sweep,
  payload and battery masses and positions, measured clearances, and human
  fit/strength review. LabVIEW M0 remains blocked. No hardware operated.
- Windows validation: **443 passed, 5 existing symlink-permission skips**.
  All 20 focused tests passed. Native Qt verified the provenance form and
  viewport at 1024 × 640. Ruff, compileall, doctor and the diff check passed.
- Next milestone: build an offline drivetrain kinematics and navigation
  simulation. Require measured wheel centers, radii, roller/traction
  directions and sign conventions for any robot-specific model. Test
  full-rank identifiability and recovery from degenerate geometries before
  enabling robot-specific predictions. Keep motion simulated.

## Previous checkpoint — Milestone 6A electrical engineering

- Branch `feat/milestone-6a-electrical-engineering` builds on [PR #34](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/34) at `8be7cfd`.
- From the Windows source app, open **Electrical Engineering → Driver boards**. Add one row per
  physical driver, with a unique board label, exact model, revision, channel
  count and cited voltage/current ratings. In **Motor allocation**, assign FL, FR, RL and RR by board
  and zero-based channel. Enter the motor label, direction convention, cited
  ratings, proposed motor rail and encoder resource. For an MXP-MD2, the
  reference displays the logical PWM, enable, direction and encoder resources.
- **Plan review** counts distinct assignments backed by entered board data
  and flags duplicate channels, shared controller resources, unsupported
  wiring rows, and missing or incompatible specifications. It uses the
  current Sensor Diagnostics routes and reservations. Save the plan locally.
  A named desk review applies to the recorded draft and reservation set.
  Physical verification remains pending.
- **Supply budget** estimates running current, nominal input power and a
  simultaneous motor-stall scenario from the entered, cited values. The two
  budgets describe motor and logic rails. Separate lift and servo loads
  require their own review. The wiring map is
  an editable table with evidence and compatibility per proposed connection.
  It does not generate a schematic or send any controller commands.
- Pending physical work includes driver count, board revisions and the
  VNH5019 carrier identity, motor model/rated voltage/current, actual battery
  chemistry/full-charge voltage/capacity, sensor wiring, MXP and jumper
  allocation, ground paths, harness and protection ratings, and independent
  safe-stop review. The VNH5019 IC datasheet cannot establish a carrier
  board's rating. See the [approved electrical design](../design/ELECTRICAL_POWER_AND_IO.md),
  [NI myRIO-1900 guide](https://download.ni.com/support/manuals/376047c.pdf),
  and [ST VNH5019A-E datasheet](https://www.st.com/resource/en/datasheet/vnh5019a-e.pdf).
- LabVIEW M0 remains blocked at the 5A checkpoint. Milestone 6A performed no
  live hardware reads or writes and used the existing desktop app from source.
- Windows validation: **436 passed, 5 existing symlink-permission skips**.
  The 20 focused tests passed after splitting the board and motor tables
  into separate tabs. Native Qt confirmed all four motor rows fit at
  1024 × 640. Ruff, compileall, doctor and the diff check passed.

## Previous checkpoint — Milestone 5A scripting diagnosis

- Branch `feat/milestone-5a-m0-diagnostics` builds on [PR #33](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/33) at `7687cb4`.
- NI License Manager 4.4 showed **LabVIEW 2019 → Development System →
  Licensed**. LabVIEW remains 32-bit `19.0f2`. The VI Server checkbox and the
  manually created scalar Add save/reopen/run check remain unverified.
- The exact NI Community sample was still in ActiveX `eRunTopLevel`
  (execution state `2`) after the earlier client timeout. Its native diagram
  export showed a **File Dialog** and described opening and running the
  generated VI. A bounded `Abort` on that sample returned it to `eIdle`
  (`1`). This confirms the timeout left the server-side VI running.
  The exact wait within that interactive sequence was unobserved.
  Error `0x408` affected enumeration of loaded VIs. The explicit sample
  path still opened and its state could be read.
- A distinct, installed LabVIEW 2019 `Creating New VI From Scratch.vi`
  example with **Operation = Add** returned from asynchronous Run and
  reached idle within the bounded poll. LabVIEW opened a new front panel
  and block diagram. Its design uses an array and arithmetic subVI.
  The editor capture timed out and Save As did not expose a usable dialog.
- **Scalar Add M0 remains blocked.** No saved, reopened `Add_Two_Numbers.vi`,
  functional cases or generated-VI SHA-256 were obtained. The evidence
  validator now requires both specified arithmetic cases before accepting
  a reviewed M0 record. The native runner remains gated.
- Windows validation passed with **427 tests and 5 existing
  symlink-permission skips**. The 21 focused tests, Ruff, compilation,
  doctor, and the diff check passed.
- Next, resume on the visible local LabVIEW editor. Confirm the VI Scripting
  checkbox and manually save, reopen and run a simple host Add VI. Then use
  the [BuilderProbe procedure](../../native_labview/README.md) with an explicit
  output path and no dialog or automatic run. Reopen the exact scalar artifact
  and record both arithmetic cases before enabling any runner.

## Previous checkpoint — Milestone 5A native LabVIEW preparation

- Branch `feat/milestone-5a-native-add-vi` builds on [PR #32](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/32) at `d553c2e`.
- **M0 blocked.** Windows reported a 32-bit LabVIEW 2019 executable at
  version `19.0f2`. The local ActiveX server returned the same version and
  opened installed NI examples with an idle, editable VI reference. NI VI
  Scripting examples are installed. Development license usability and
  the VI Server scripting setting could not be confirmed in the editor.
- The published NI Add scripting example opened through ActiveX, but its
  synchronous Run call did not return within 12 seconds. The editor window
  capture timed out, and the VI Server denied access to the loaded-VI list
  with LabVIEW error `0x408`. The cause of the scripting timeout remains
  unconfirmed. A separate save-copy of the installed arithmetic example
  did complete. A fresh ActiveX client reopened it in edit mode and read
  saved format `19.0`. Reference-copy SHA-256
  `aaa574ee3bcaa3148b83f928e74309724e82290ae3eda706a729853e3565c2d4`.
  No `Add_Two_Numbers.vi` was generated, no reopen or arithmetic test passed
  on a generated artifact, and no generated hash exists.
- **Generate VI Plan** and **Validate Specification** use the existing
  planner and schema/graph checks. **Build Native VI** checks current approval,
  local host target, and the single-Add shape, then reports the missing native
  prerequisites. **View Verification Result** shows the evidence ladder.
  Opening a generated VI requires a completed native artifact. Mock reports
  remain available through the existing approved mock build workflow.
- The native approval gate requires reviewed evidence of a usable development
  license, 32-bit LabVIEW 2019 scripting, the reopened artifact, and the
  `2 + 3 = 5` case. The local saved Add VI must match its recorded SHA-256.
  No native runner is wired in. No myRIO, FPGA, sensor, or motor action was
  performed in this milestone.
- Windows validation: **426 passed, 5 existing symlink-permission skips**.
  Ruff, compileall, doctor, and the diff check passed.
- Next, open LabVIEW 2019 interactively on the Windows desktop. Confirm the
  development license in NI License Manager, confirm VI Scripting in **Tools
  → Options → VI Server**, and create and run a blank host VI in a private
  folder to separate editor/license problems from scripting failures. Then
  follow the [BuilderProbe worksheet](../../native_labview/M0_WORKSHEET.md)
  and [procedure](../../native_labview/README.md) to generate the host Add VI,
  inspect its panel and wiring, reopen it, and record functional results
  and hashes before wiring a runner to the approved-job queue.
- References: [NI ActiveX support](https://www.ni.com/docs/ar-SD/csh?context=lvcore_lvconcepts_using_activex_with_labview),
  [NI VI Server options](https://www.ni.com/docs/ar-SD/csh?context=lvcore_lvdialog_vi_server_config_options)
  and [NI Add scripting example](https://forums.ni.com/t5/Example-Code/Programmatically-create-a-LabVIEW-VI/ta-p/3494944).

## Previous checkpoint — Milestone 4B sensor diagnostics

- Branch `feat/milestone-4b-sensor-diagnostics` builds on [PR #31](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/31) at `68673dd`.
- **Real external sensor verification: BLOCKED — NOT WIRED.** The controller's
  USB identity was verified in 4A. No external sensor was read, no actuator
  was commanded, and no VI, target software or FPGA configuration was deployed.
- Launch `python -m labview_ai.ui` and open **Sensor Diagnostics**. Pick a
  sensor and start simulation at 1–20 Hz. Select a channel for the rolling
  chart. Record and export CSV with UTC observation time, simulated elapsed
  time, sensor, channel, units and `SIMULATED` provenance on every row. Each
  recording holds up to 6,000 samples in memory. The webcam shows frame
  markers without capturing images.
- Use **Configuration & Wiring** to save the reported model, revision,
  proposed resource and simulation rate. Use **Pin Reservations** to record
  known MXP owners by side. Conflicts are shown against the saved or drafted
  sensor routes and the team-entered reservations. The app saves these
  settings locally and does not apply them to the controller. Unknown sensor
  connector assignments and supply requirements stay unknown.
- The read-only acquisition interface covers capability and connection
  states, rate limits, timeout handling, finite values, fresh timestamps and
  status logging. Adapters must enforce the provided I/O timeout. The app ships
  with a disabled hardware adapter and no live external sensor transport.
- Windows validation: **421 passed, 5 existing symlink-permission skips**.
  Ruff, compilation, doctor, and the diff check passed. A native Qt source
  smoke run rendered an IMU chart and recorded simulated data at 20 Hz.
- Before a supervised external read, identify the exact sensor and board
  revisions, verify the wiring and supply against vendor documentation, record
  the actual reservations and target software, and agree on a bounded test.
  Keep actuator power isolated. Record physical evidence separately from CSV
  simulation. See the [NI myRIO-1900 guide](https://download.ni.com/support/manuals/376047c.pdf)
  and [Kauai Labs navX-Micro guide](https://pdocs.kauailabs.com/navx-micro/wp-content/uploads/2019/02/navx-micro_robotics_navigation_sensor_user_guide.pdf).

## Previous checkpoint — Milestone 4A read-only myRIO connection

- Branch `feat/milestone-4a-myrio-connection` builds on [PR #30](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/30) at `fb90be9`.
- Run `python -m labview_ai.ui` and open **myRIO Connection**. For USB,
  select **Detect myRIO** to check the Windows NI USBLAN adapter. When it
  matches the default subnet and the address field is empty, the panel fills
  in the default USB address. For Ethernet, enter the controller's known
  private IPv4 address from NI MAX or the documented network configuration.
  Select **Test Connection** for either route.
- **Test Connection** reads the model, firmware and OS through NI System
  Configuration. The displayed result is timestamped. Failed tests clear
  the displayed identity and details. The last successful timestamp stays
  visible for the same selected address. The panel does not poll in the background.
- **Check NI Software** checks standard Windows installation locations,
  executable bitness and NI package entries. Confirm target visibility in
  NI MAX under **Remote Systems**. **Export Diagnostics** saves status,
  timestamps and host checks without network identifiers or raw device strings.
- Physical USB test through the desktop panel on Windows at **2026-11-20 05:28:26 UTC** retrieved model
  `myRIO-1900`, firmware `8.8.0f0` and OS `Linux-ARMv7-A` through the
  installed NI API. Local inventory found 32-bit LabVIEW 2019, 2019 and 2021
  toolkit package entries, 2019 Real-Time and target support, CompactRIO,
  NI MAX and the NI System Configuration runtime.
- Ethernet, NI MAX target visibility, licensing and the installed target
  software set remain unverified. The test performed no firmware changes,
  deployment, FPGA writes or actuator commands. The existing Windows
  executable remains the internal 3C candidate.
- Windows source validation: **406 passed, 5 existing symlink-permission
  skips**. Ruff, compileall, doctor and the diff check passed.
- NI references: [Default USB connection and NI MAX](https://knowledge.ni.com/KnowledgeArticleDetails?id=kA00Z000000P8bpSAC&l=en-US),
  [2019 Toolkit requirements](https://www.ni.com/pdf/manuals/375387f.html),
  [NI session initialization](https://www.ni.com/docs/en-US/bundle/ni-system-configuration-function-reference-for-labwindows-cvi/page/topics/nisyscfginitializesession.html)
  and [NI system property reads](https://www.ni.com/docs/en-US/bundle/ni-system-configuration-function-reference-for-labwindows-cvi/page/topics/nisyscfggetsystemproperty.html).

## Previous checkpoint — Milestone 3C Windows release candidate

- Branch `feat/milestone-3c-windows-release`, built from implementation commit
  `f28d373187be56e6167a9ad92a442025a0b3a177`. Published parent is
  [PR #29](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/29)
  at `4454f13`.
- Windows x64 internal portable candidate `0.2.0rc1`, with PE version/icon,
  one-folder EXE, STEP backend, first-run instructions, wheel notices,
  and a hashed bundle manifest. The build environment is pinned to CPython
  3.12.16 and `packaging/windows-release-requirements.txt`.
- Final full suite on Windows 10 Home build 19045: **387 passed, 5 existing
  symlink-permission skips** in 13.85 seconds. Ruff, compileall, doctor and
  diff check passed.
- Extracted the final ZIP outside the repository. Verified 385 manifest
  hashes, Windows version metadata, and a native Qt smoke run with a
  temporary application profile and the development Python environment
  removed from the launch path. Verified component and MD2 pinout lookup,
  chat/history, offline PDF reopen/citation and page rendering, OAuth
  library loading, STL/OBJ/STEP, and the separately supplied approved 62534
  STEP. The normal disconnected Drive state was exercised.
- ZIP SHA-256: `A22882E7F5A3604A3CFA6A63C28F39A3C22A28458F01CB6D927CCE4EE836440D`.
- EXE SHA-256: `E0D658ED4E57DC67C0488EBE077E804E4A6D5C79AEB1DF6DBF3D1E0C7C94679E`.
- Local archive, extracted app and evidence:
  `C:\Users\Akram\Documents\Codex\2026-11-18\of-x20\outputs\RobotEngineeringAssistant-0.2.0rc1-win-amd64-Verified`.
- GitHub Actions workflow defines a Windows 2025 build and frozen smoke
  job. It uploads diagnostics only. This checkpoint records local
  results, not a hosted CI pass.

### Production promotion blockers and next exact step

1. No team Desktop OAuth client JSON or authorized test account was provided
   for this run. Use the team's Desktop OAuth setup to sign in, import one
   approved Drive PDF and one Google Doc, confirm page citations, sync, revoke
   access, and reopen both cached sources offline.
2. The available computer is Windows 10 Home. There is no accessible clean
   Windows machine or VM in this session. Repeat the portable checks on a
   clean supported Windows x64 machine with a standard user profile.
3. Complete the [redistribution review](../../packaging/REDISTRIBUTION_REVIEW.md).
   The exact notices, corresponding sources and library replacement check
   remain open, as do first-party distribution terms. After these checks,
   prepare and test the installer and publish signed release assets. The
   local archive is an internal candidate.

## Previous checkpoint — Milestone 3B

- Milestone 3B source implementation: `b35c64a39b85e7b24d5be8c9ffcbb1dc2655c84b`
  on `feat/milestone-3b-remote-research`.
- Parent: [PR #28](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/28)
  at `9c27818`, through PRs #27, #26, #25, #24 and #23.
- Full Windows suite: **378 passed, 5 skipped** in 13.59 seconds.
  The five existing skips require Windows symlink permissions. Ruff,
  compileall, doctor and the diff check passed.
- Live public test: retrieved and indexed the official NI 376047C PDF
  through the app's publisher transport. All 32 pages indexed. The
  supply-range answer cited PDF page 24 and the publisher URL.
- Drive tests used controlled HTTP and OAuth responses. They exercised
  desktop client configuration and PKCE, folder listing, refresh on 401,
  denied downloads, export, synchronization, revocation and offline cache.
  A real Google user consent and private Drive import were **not tested**.

## Use from source

Update the environment with `python -m pip install -e ".[ui,dev]"` or the
equivalent `uv pip install` command, then run `python -m labview_ai.ui`.

- **Research & Sources → Public sources** retrieves the selected official PDF
  and links it to the selected component, if supplied. Use the built-in
  myRIO guide or paste a direct HTTPS PDF URL on an approved publisher host.
  The cache records the final URL, publisher, fetch time, and any reported
  modification and content-version headers. A hardware revision must come
  from the applied document or user input.
- **Research & Sources → Google Drive** requires the team's own Google Cloud
  OAuth **Desktop app** client JSON with Drive API enabled. Configure the
  consent screen and add authorized testers as needed. Select the JSON
  locally and finish Google consent in the system browser. Follow the
  [Google desktop OAuth setup](https://developers.google.com/identity/protocols/oauth2/native-app).
- Drive authorization requests `drive.readonly` so the user can browse and
  search authorized files. Google policy or Workspace administrators may
  restrict this scope. Only explicit file selections are imported. Folder
  selection browses its contents. Direct PDFs download as PDFs, and Google
  Docs, Sheets and Slides export through the Drive API as PDFs.
- Select a cached Drive source and click **Sync selected Drive source** to
  update its indexed content. A changed provider version clears the prior
  document revision label pending review. Failed sync leaves the old copy.
- **Disconnect and revoke** drops session credentials even if Google is
  unreachable. If remote revocation cannot be confirmed, remove the grant
  through Google Account settings. Tokens are held in memory, so the app
  asks for consent again after restart. The chosen OAuth JSON and approved
  offline copies remain where they were stored. Remove cached copies with
  **Remove source**. Drive file ACLs are never modified.

## Milestone 3B scope

Public research currently supports direct PDF retrieval and a curated
reference entry. General web search and HTML indexing remain outside this
slice. Cached reference metadata does not establish installed hardware
identity, electrical compatibility, or physical tests.
