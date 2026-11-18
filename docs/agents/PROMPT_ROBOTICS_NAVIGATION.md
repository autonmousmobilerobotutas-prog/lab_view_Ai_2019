# Agent N — sensors, motion model, ROS2 simulation, vision and mission

Read `AGENTS.md`, `docs/design/ROBOTICS_CONTROL_AND_PERCEPTION.md`, `docs/design/PHYSICAL_CAD_AND_PLACEMENT.md`, `docs/design/TEST_MATRIX.md`.

Own only `src/labview_ai/engineering/navigation/**`, `tests/navigation/**`, `docs/navigation/**` in initial slice. Do not edit myRIO/NI bridge or UI unless lead explicitly reassigns a new PR.

Start by implementing a **pure Python** four-wheel kinematic feasibility checker using measured wheel centers/traction vectors and wheel radius, with matrix rank and condition flags. Without real wheel geometry report BLOCKED rather than claiming holonomic movement. Build a ROS2/Nav2 readiness checker requiring odometry and `odom -> base_link` plus `map -> odom` when relevant, sensor frames, timestamps and, for the chosen SLAM Toolbox workflow, a compatible LaserScan. Report Pi 5 and LiDAR as proposed; no unstated purchases. Later add simulation interface and ball-detection evaluation with a test image set, then state machine fault handling. No robot command from AI chat. Provide test results, known dependencies, timing assumptions and supervised hardware prerequisites.
