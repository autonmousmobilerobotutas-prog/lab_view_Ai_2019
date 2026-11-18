# Agent E — MD2, 4-drive architecture, power and I/O safety

Read `AGENTS.md`, `docs/design/ELECTRICAL_POWER_AND_IO.md`, `docs/ROBOT_HARDWARE_BASELINE.md`, `docs/design/TEST_MATRIX.md`.

Own only `src/labview_ai/engineering/electrical/**`, `tests/electrical/**`, `docs/electrical/**`; never edit the native VI bridge or shared contracts. Implement a **nonactuating, read-only** MD2 pin ownership / jumper conflict checker. The sheet documents M0 and M1 channels, encoder channels, current-sense AI0/AI1, Sharp IR AI0 and line board AI0-AI3. Recognize one MD2 has 2 motor outputs and the second VNH5019 report is ambiguous.

First acceptance: detect illegal simultaneous AI0 owners or unverified board count; explain conflict with source, ask for actual board label/jumper states; never emit an approved physical wiring diagram. Power budget worksheet must separate old motor 8.7 A reference stall from measured actual motor current and never recommend a fuse without actual battery/wire/connector/switch ratings. Do not connect or energize hardware. Output tests, source traceability and a human-review checklist.
