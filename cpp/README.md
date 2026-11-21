# C++ robot navigation simulator

The C++17 library `robot_core` and the local `robot_cpp_sim` process use
hypothetical robot geometry. They build with the standard library and have no
Qt, Python, NI, or ROS 2 build dependencies.

## Build and run on the laptop

Use CMake 3.16 or later and a C++17 compiler. On Windows, run from the
compiler's developer shell if using MSVC. On Ubuntu or WSL2, use the native
Linux toolchain. These commands assume an available Ninja installation.

```sh
cmake -S cpp -B build/cpp -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/cpp
ctest --test-dir build/cpp --output-on-failure
```

On Windows PowerShell, set the worker path before launching the source app.

```powershell
$env:LABVIEW_AI_CPP_SIM = (Resolve-Path build/cpp/robot_cpp_sim.exe).Path
.venv/Scripts/python.exe -m labview_ai.ui --skip-probe
```

On Linux, set `LABVIEW_AI_CPP_SIM` to the absolute path of the executable
without the `.exe` suffix. In **Navigation Simulation → Drive**, choose **C++ local
process**, then run the built-in waypoints or step the virtual robot with a
body twist. Switching the backend resets the simulated pose and preserves the
applied scenario. If the worker is missing, exits, or fails to reply, the
desktop stops stepping and reports the error. Select **Python** explicitly
to use the established Python backend. Virtual setup storage and file format
are shared by both backends. The Windows executable distribution is unchanged.

## Model and verification

- Coordinates and configuration match the existing simulator. Body +X points
  right, +Y forward, and positive yaw is counterclockwise. For a wheel at
  `(x,y)` with unit traction `(tx,ty)`, positive wheel rate is
  `(tx*vx + ty*vy + (-y*tx + x*ty)*yaw_rate)/radius`. Order is FL, FR, RL, RR.
- Thin QR solves forward kinematics. The rank test and Frobenius condition
  estimate use a scaled yaw column so units are comparable. The simulator
  requires rank three and a condition estimate at most 100,000. It integrates
  constant body twists over 50 ms and independently reconstructs odometry
  using quantized encoder deltas. Ground truth and estimated odometry are
  displayed separately.
- A common wheel-rate scale preserves commanded twist direction. C++ desktop
  mode also limits each virtual wheel acceleration to 80 rad/s² using common
  interpolation between rate vectors. Collision, fault, timeout and arrival
  set rates to zero immediately. The Python grid planner supplies conservative
  route segments. C++ checks those segments and then executes waypoints using
  encoder odometry. Pause freezes the virtual clock.
- Parity tests disable the C++ acceleration limit to reproduce Python's
  instantaneous-rate behavior. They compare pure lateral, forward, yaw,
  combined and speed-limited commands with and without encoder bias, using
  exact counts and absolute numerical tolerance of `1e-10`. The demo also
  verifies the arrival tick. With the C++ worker path set, run
  `python -m pytest tests/test_cpp_navigation.py` for parity and Qt integration.
- `robot/hal.hpp` defines device boundaries, a simulation-only adapter with
  disabled-by-default outputs and a 200 ms freshness watchdog, and an
  unavailable myRIO adapter. Sensor samples carry simulated timestamps. Camera
  data is a placeholder. The executable uses the virtual dynamics directly.
  `robot/adapter.hpp` exposes transport-independent velocity, telemetry,
  fault, sensor and mission state for a future ROS 2 implementation. For
  ROS body coordinates, an adapter must transform core `(x,y)` into
  `(y,-x)` before using ROS's forward/left axes. No Raspberry Pi tests were run.

## Local worker protocol v1

One request per ASCII line, maximum 64 KiB, with exactly one reply per
request. All numbers use the C locale. Requests start with `V1 <positive_id>`.
The desktop permits one in-flight request and uses a 2.5 s response watchdog.

| Command | Fields after command |
| --- | --- |
| `HELLO` | No fields |
| `CONFIG` | Arena width, height, footprint radius, start X/Y/yaw, follow speed, max wheel rate, acceleration limit, encoder bias %, then four wheels (X/Y/radius/traction degrees/ticks per revolution), then obstacle count and X/Y/width/height per obstacle |
| `STEP` | Body X/Y velocity and yaw rate |
| `ROUTE` | Count, then X/Y and waypoint flag (0 or 1) for each route point |
| `FOLLOW` | No fields. Advance active waypoint tracker by one virtual step |
| `STOP` | No fields. Zero virtual rates and stop tracking |

Configuration uses metres, radians, seconds and the existing degree-based
wheel angles. A zero acceleration limit selects parity behavior. The worker
returns JSON lines with `version`, `id`, `ok` and either an `error` or
`mode: "SIMULATED"`. After configuration, successful replies carry state,
truth and odometry triples, counts, rates, accepted ticks, waypoint arrivals,
matrix rank and condition estimate. An invalid command produces an error
and stops simulation progress. EOF exits the process.

## NI target preparation

See [myRIO ARMv7 readiness](MYRIO_READINESS.md).

## Virtual camera

See [Vision Simulation](VISION.md) for the C++ pixel detector, camera
geometry, separate local worker and desktop workflow.

## Virtual lift and gripper

See [Manipulation Simulation](MANIPULATION.md) for the native model,
desktop demo, virtual fault controls and future mission interface.

## Autonomous pick-and-carry

See [Autonomous Mission Simulation](MISSION.md) for the one-command
demo, shared C++ world, mission states, and evidence export.
