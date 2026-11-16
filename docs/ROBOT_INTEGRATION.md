# myRIO and Studica robot integration

## Baseline

The autonomous pick-and-carry robot is planned around NI myRIO-1900, LabVIEW 2019 and Studica toolkit, with four omni drive motors, encoders, IR/ultrasonic sensors, navX-Micro IMU and planned camera/arm features. **Do not label planned features as implemented or tested.**

## Critical motor constraints

The MXP-MD2 datasheet identifies **two motor channels per adapter**, not four. Four motors require a verified combination of actual controllers and channel mappings. Pin assignments, motor polarity, battery voltage, current limits, channel ownership, encoder wiring, and sensor conflicts must be physically checked before generating target-specific code.

## Robot capability catalog

| Family | Example | Required evidence |
|---|---|---|
| myrio.digital | DIO operations | Local toolkit and terminal verification |
| studica.motor | Open, command, stop | Approved subVI and driver-channel map |
| studica.encoder | Read and zero count | Connected encoder configuration |
| sensor.range | Ultrasonic/IR distance | Exact model and input pins |
| sensor.imu | navX heading/zero | Bus/address and subVI verification |
| robot.motion | Omni-wheel speed allocation | Wheel geometry and signs |
| robot.arm | Joint/lift/gripper | Actuator and limit-switch configuration |
| robot.vision | Webcam/ball color detection | NI vision licensing, camera and drivers |

## Hardware profile

Required design fields: controller, LabVIEW/toolkit version, target name, driver models, motor/channel map, supply voltage, DIO/analog assignments, sensor bus addresses, encoder definition, emergency-stop method, output limits, verification owner/date.

Unknown hardware fields → **block hardware-specific generation** or generate a non-running architecture sketch.

## Safety workflow

Human-review plan → build-only native VI → offline/simulated test → hardware checklist (wiring, power, fuse, wheel lift, emergency stop, limits) → supervised physical run. AI output or a valid Run arrow is not permission to energize motors.

No automated FPGA flashing, hardware deployment, or unsupervised movement.
