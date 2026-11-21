# Manipulation Simulation

Build `cpp/` with the same CMake commands as navigation and vision. On
Windows PowerShell, select the native worker and start the source app.

```powershell
$env:LABVIEW_AI_CPP_MANIPULATION = (Resolve-Path build/cpp/robot_cpp_manipulation.exe).Path
.venv/Scripts/python.exe -m labview_ai.ui --skip-probe
```

On Linux and WSL2 set the variable to the absolute native binary path
without `.exe`. The workspace reads either navigation backend's virtual pose.
It sends commands only to its dedicated manipulation process.

## Desktop demo

1. Leave the navigation simulator at its default start. Open **Manipulation
   Simulation**, then select **Initialize → Home lift → Open gripper**.
   Wait for each action to finish. The reachable setup starts with object
   #1 at (0.70, 1.23) m. **Attempt grasp** aligns the lift, closes the jaws,
   and waits for simulated contact feedback.
2. Enter a target of 0.40 m and select **Lift payload**. The payload follows
   the lift and updates when the virtual chassis moves with enough carry
   clearance. Stop the virtual chassis, then select **Release object** to
   lower the payload to the virtual floor before opening the gripper.
3. Use **Scene and faults → Load out-of-reach demo**, initialize the new
   scene, and attempt a grasp. The worker reports a reach or alignment
   fault without changing attachment. The same screen can inject a missing
   end stop, stall, lost payload, failed release, or missed grasp.
4. The **Geometry** tab edits hypothetical travel, motion limits, jaw
   width, tool center and tolerances. **Scene and faults** edits initial
   objects and can copy virtual ball positions from the authored Vision
   scene. IDs follow that scene's ball order and the imported masses are
   hypothetical. **Save setup** and scenario import/export store authored
   geometry and initial setup separately from running attachment state.

Pause freezes the virtual manipulation clock. **Step 50 ms** advances one
worker tick. **Stop** latches a halt with the current jaw opening and the
attached object retained. **Reset fault / stop** clears the injection and
acknowledges the halt. Unpause to resume timed updates. Failed placement
holds the payload. An injected lost payload settles at its last horizontal
position where floor clearance is valid, or records unresolved floor contact.
If a worker exits or times out, the desktop invalidates its runtime snapshot.
Explicit initialization creates a new simulation from the initial setup.

## Model and assumptions

- Hypothetical defaults use 0–0.65 m lift travel, 0.28 m/s lift speed,
  0.60 m/s² acceleration, a 0.02–0.32 m jaw opening range, and 0.20 m/s
  jaw opening rate. The lift targets a stopping-distance profile with
  a per-tick acceleration cap. A deliberate stop or fault halts immediately.
- Body +X is right, +Y is forward, +Z is up, and positive yaw is
  counterclockwise. The default tool center is (0, 0.48, 0.10 + lift) m in
  the body frame. A separate approach yaw sets the gripper's lateral and
  approach axes. Attachment stores the object's actual relative offset,
  so it follows translation, yaw, and lift with no snap on grasp.
  [Rigid transforms reference](https://modernrobotics.northwestern.edu/nu-gm-book-resource/3-3-1-homogeneous-transformation-matrices/).
- A grasp needs a stationary chassis, horizontal and vertical alignment,
  a diameter inside jaw limits, enough open jaw width, and verified
  simulated contact. The 0.45 kg default is a virtual eligibility limit.
  Spheres and boxes use a simplified diameter envelope. Compliant contact
  within the configured alignment tolerance is abstracted by attachment
  feedback. The model does not estimate contact forces, deformation, tipping,
  drive dynamics, current, or structural loads.
- Static box obstructions use conservative swept envelopes for tool and
  payload movement. Imported navigation rectangles receive hypothetical
  0.65 m heights. Other payload positions and floor contact are checked
  for overlap. This simplified approach can reject geometrically tight
  placements. It is not a full 3D collision or dynamics engine.

The native simulated driver implements the existing read-only feedback,
clock, safety and actuator contracts. The wheel-write entry always rejects.
Its lift/jaw commands need an armed, idle, stationary simulation and a
timestamp within 150 ms of the virtual clock. End-stop, stall, missed grasp
and release feedback can fault the state machine. There is no NI target
driver in this worker.

## Local protocol and 7D boundary

The persistent process accepts `MANIP1 <positive-growing-id> <command> ...`
ASCII lines up to 8 KiB and returns one typed JSON status line per request.
`CONFIG` supplies base pose, lift min/max/initial/speed/acceleration, jaw
min/max/rate, tool mount X/Y/Z, approach yaw in degrees, lateral/approach/
vertical tolerances, carry clearance, payload limit, object and obstacle
counts, and their fields. Objects are `id shape diameter mass x y` with
shape 0 sphere or 1 box. Obstacles are `x y width depth height`. Dimensions
are in metres, masses in kilograms, and the base pose yaw is in radians.
Up to 16 objects and 24 obstructions are accepted.

After configuration, `INIT`, `HOME`, `OPEN`, `CLOSE`, `GRASP`,
`MOVE`, `CARRY`, `RELEASE`, `RESET`, and `INJECT` take a virtual timestamp.
`GRASP` also takes the selected object ID, `MOVE` and `CARRY` take a lift
target, and `INJECT` takes an integer 1–5 in the fault-list order above.
`STEP x y yaw stationary` advances the fixed clock and ingests virtual base
feedback. `STATE` queries without advancing time. `STOP` is untimed so a
stale timestamp cannot suppress a stop. Malformed requests latch the worker
halt. Successful telemetry includes `mode: "SIMULATED"`, an acceptance
flag, phase and reason, end-stop and jaw feedback, object positions, and
the attachment offset. The Qt client has one in-flight command and a 2.5 s
watchdog.

In 7D, the caller can pass a timestamped vision observation through its
freshness checks and use `propose_pickup` to form a candidate base pose
from the estimate and sensitivity. Route planning and final clearance
validation belong to the mission coordinator. The simulator still requires
known simulated object ID, stationary base feedback, actual grip geometry
and attachment confirmation before carry. An observation by itself does not
authorize movement. Physical use requires verified travel, geometry, motor
and jaw limits, rated payload, homing and feedback validation, confirmed
retention under power loss, and an independently tested emergency stop.
