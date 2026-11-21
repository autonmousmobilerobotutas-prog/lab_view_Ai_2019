# Autonomous Mission Simulation

Build the C++17 targets with the CMake commands in [the C++ README](README.md).
On Windows PowerShell, select the newly built local worker and launch the
source desktop app.

```powershell
$env:LABVIEW_AI_CPP_MISSION = (Resolve-Path build/cpp/robot_cpp_mission.exe).Path
.venv/Scripts/python.exe -m labview_ai.ui --skip-probe
```

On Linux or WSL2 use an absolute native executable path without `.exe`.
Open **Autonomous Mission Simulation** and select **Start Autonomous Mission**.
The default scenario has a four-wheel omni robot, red and blue balls, a
vertical obstruction, and a delivery zone. **Scene and delivery** edits the
target color, arena, start, balls, obstructions, metric height assumption,
and destination. Save locally or import/export versioned scenario JSON.

**Pause** holds the virtual clock after any pending small step batch. Clear
it to resume, or advance one 50 ms step at a time. **Stop** latches a
simulated halt and preserves a held payload. **Reset** returns to the initial
setup. If a simulated payload is still held, discarding that entire virtual
run requires explicit confirmation. **Inject virtual fault** can stage the
selected fault before start or apply it to the appropriate phase of a running
mission. **Export mission evidence** records the scenario, current state,
transition timestamps, sampled truth and odometry, attachment states,
accepted visual observations, and final placement error.

## Ownership and ordering

One `robot_cpp_mission` process owns the full hypothetical world. It invokes
the existing C++ navigation, pixel detector, and manipulator library in
process. The separate navigation, vision, and manipulation labs retain their
own independent sessions.

1. Advance the common 50 ms clock. When navigating, compute a candidate
   chassis step and let the virtual tool and payload follow it.
2. Commit the chassis update if the manipulator accepts the pose. If a tool
   or payload collision prevents the step, keep the last coherent pose.
3. Render frames from the new ground-truth pose and object transforms.
   Run the RGB detector and timestamp observations on the same virtual clock.
4. Apply the mission transition given current feedback and record events.

The drivetrain owns true and estimated chassis poses. The manipulator owns
object positions and attachment. The renderer receives those positions
including the held ball's actual height, so a lifted ball no longer renders
at its previous floor location. For planning, the controller uses the
pixel-derived observation projected with the odometry pose and the entered
center-height assumption. The virtual contact check uses true object
positions only to evaluate grasp and placement. Object IDs enter the mission
when the simulated gripper finds unique eligible contact. Navigation starts
from an offset standoff and holds its configured heading rather than driving
through the target.

A bounded visibility graph uses the existing chassis swept-segment clearance
test. Carry routes inflate the obstacle and wall clearance for the tool and
payload envelope before routing. The existing wheel controller tracks the
route from odometry and continues testing collisions. Completion checks the
detached object's floor height and its center distance from the delivery-zone
center. The circle in the UI represents that center tolerance.

## Transition and recovery policy

| Stage | Required evidence | Failure and recovery |
| --- | --- | --- |
| Initialize and home | Armed virtual driver and lower end-stop feedback | Missing feedback or timeout stops the run |
| Search and validate | One plausible selected-color RGB candidate with fresh metric observation | Up to six acquisition attempts with a short wait between them. Ambiguity stops immediately |
| Plan and navigate to pickup | Clear standoff route, odometry arrival, stopped chassis | Missing route, collision, or navigation timeout stops the run |
| Verify pickup and open jaws | Fresh consistent observation within 0.24 m of the previous estimate and checked horizontal alignment | Bounded reacquisition and up to two small alignment corrections. Refuse pickup outside tolerance |
| Grasp and lift | Valid physical simulation geometry, confirmed attachment and carry-ready feedback | Missed contact, excessive object size or lift fault stops the run |
| Plan and carry | Attachment maintained and payload-clear route | Invalid destination, blocked route, collision, timeout or loss stops the run |
| Lower, release and verify | Stopped chassis, valid floor placement, detached object inside destination tolerance | Release failure preserves attachment. An unverified release cannot complete |
| Terminal state | Verified completion, explicit operator stop, or reported failure | Operator review and explicit reset are required before another run |

Observations expire after 0.40 virtual seconds. The controller reacquires
after motion and again after opening the jaws. Bearing-only, clipped,
implausible, ambiguous and stale observations cannot authorize motion.
The renderer, geometry and perception are synthetic, with fixed hypothetical
calibration, a color threshold, planar floor, opaque box obstacles and ideal
omni-wheel dynamics. The demo evaluates one object per run and does not
model physical contact forces, unmodeled moving obstacles, camera exposure,
or safe stopping under power loss.

## Local protocol

`MISSION1 <growing-id> <command> ...` uses ASCII requests up to 8 KiB and
validated JSON replies up to 192 KiB. `CONFIG` accepts target color, arena
dimensions, start X/Y/yaw, destination X/Y/tolerance, ball center-height
assumption (`-1` for unknown), ball count, obstacle count, up to eight balls
and up to twenty rectangles. Ball fields are X/Y/radius/mass/color. Box fields
are X/Y/width/depth. Geometry is in metres, yaw radians, mass kilograms,
and color is 0 red, 1 green, or 2 blue.

`START`, `STEP`, and `INJECT` require the exact current virtual tick.
`STEP` also takes a tick count 1–12. Fault codes 1–8 follow the desktop fault
list. `STATE` retrieves current telemetry. `FRAME` adds the most recent RGB
frame and validated bounding boxes. `REPORT` adds trajectory and detection
evidence. `STOP` has priority and requires no timestamp. `RESET` takes 1 only
if discarding a stopped or failed held-object run was explicitly confirmed.
Malformed requests halt active simulation. The desktop watchdog stops a
silent process and invalidates live mission telemetry after failure.

The next checkpoint is integration review, Windows source and distribution
verification, and offline NI ARMv7 SDK/runtime matching. Target deployment
requires its own verified hardware and safety milestone.
