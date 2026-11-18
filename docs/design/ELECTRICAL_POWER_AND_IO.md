# Electrical architecture — myRIO, MD2, four motors, sensors and power

**Design status:** pin reference analysis and constraints; **NOT** an approved wiring schematic. The actual PCB revisions, board quantities, supply ratings, fuse values and pin allocation have not been checked on the physical robot.

## 1. Primary source-of-truth references

- [Studica MXP-MD2 motor adapter datasheet in Drive](https://drive.google.com/file/d/1PYLAjU_R5i64aLm-qFuG2-J5JLqNSj5E/view).
- [NI myRIO-1900 User Guide and Specifications](https://drive.google.com/file/d/1lsBP_-xsFaSPJjXLDNz3TqKtQoFK1F30/view).
- [WorldSkills DC motor specifications](https://drive.google.com/file/d/1Q8Zj7RRFsZTqPVGl4dABWW4FWiKRw9qg/view).
- [navX-Micro datasheet](https://drive.google.com/file/d/1ooY_kYOeSPDyuDpZ8sNVyBLBufIsZSX_/view).
- [Studica 424-asset historical technical audit](https://drive.google.com/file/d/1U1zs-f3W0T72aL3iSKRpfJEEKgJJMMYK/view).
- [NI LabVIEW myRIO Toolkit compatibility](https://knowledge.ni.com/KnowledgeArticleDetails?id=kA03q000000wx35CAA&l=en-US).

The MD2 datasheet documents **two VNH5019 H-bridge channels per board**, 8–16 V DC motor battery input **J7**, a **separate servo power J8**, 5 V regulator, two encoder headers and motor PWM/enable/direction. Its 12 A continuous / 30 A short peak figures are *controller specifications*, **not** permission to draw that current from the team's unspecified battery, wiring or connectors.

## 2. Logical power architecture

~~~text
Actual battery chemistry + voltage + capacity + connector: UNVERIFIED
              |
        [battery restraint]
              |
       [reviewed near-source protection]
              |
        [independent physical disconnect / stop]
              |
        [rated distribution / harness]
          |                   |
   motor driver A        motor driver B?
   (MXP-MD2)            (second verified board only)
     M0  M1                 M0  M1
      |  |                   |  |
      FL FR                RL RR       <-- proposed wheel-channel labels;
                                             not real assignments
   [separately reviewed regulated supply for myRIO, if required]
   [separately reviewed servo supply J8, if servo present]
   [optional Pi5 regulated supply after procurement]
~~~

This is a **power-domain block diagram, not physical wiring guidance**: supply topology, fuse/disconnect placement and independent control rail behavior require a reviewed schematic. The power kill must remove or inhibit actuator energy by physical design and not rely on a software-only stop. Provide common reference grounds only where required by actual vendor interfaces; protect against ground loops and high-current motor return through logic. The motor bridge must handle reversal/transients; do **not** add a simple diode across a bidirectionally driven DC motor without an approved circuit design.

**Four-drive question:** one MD2 = two H-bridge motor outputs. The reported "additional VNH5019 driver" could mean a standalone board or an IC already on the MD2. We cannot allocate four motors to two boards until **two physically independent dual-channel controllers (or another verified four-channel arrangement)** are confirmed. Do not present "two MD2s exist" as a verified inventory fact.

## 3. MD2 pin function reference (vendor sheet, per MXP A or B)

These are **logical myRIO channel functions on a compatible MD2**. They are NOT naked breadboard physical pin numbers or authorization to energize any connector.

| Channel/function | MD2 datasheet logical mapping | Constraints |
| --- | --- | --- |
| M0 PWM / EN / DIR | DIO8 / DIO5 / DIO6 | Correct connector and FPGA personality must be verified |
| M1 PWM / EN / DIR | DIO9 / DIO7 / DIO13 | Each is a separate motor output |
| Encoder 0 A/B | DIO1 / DIO2 | Encoder supply and polarity require data sheet check |
| Encoder 1 A/B | DIO3 / DIO4 | Count direction must be measured |
| Servo 0/1/2 PWM | DIO10 / DIO11 / DIO12 | Servo J8 is separately powered; verify servo model / pulse range |
| Ultrasonic PING | DIO0 | Confirm sensor family, electrical levels, timing and custom FPGA feature |
| Sharp IR | AI0 | Conflict with other AI0 uses |
| Line sensor board S1..S4 | AI0..AI3 | Shares AI0/AI1 with current sense and AI0 with Sharp IR |
| Motor current sense M0/M1 | AI0/AI1 with jumpers J12/J17 | Jumpers alter channel ownership; must not silently coexist |
| navX and I2C | SDA DIO15 / SCL DIO14 | Confirm board J19/J20, power and bus devices |
| Motor supply | J7, 8–16 V per datasheet | **Do not** assume other board voltages |
| Servo power | J8 separate supply | Verify required servo voltage/current |
| Encoder ports | J22 / J23 | Verify header orientation, polarity and voltage before connecting |

The team must create a **signed connector/port reservation table** per device and per MXP port; a copied Studica example can silently use an incompatible FPGA personality or analog jumper.

### Conflict matrix requiring human decisions

| Resource | Competing users | Blocking issue | Safer design response |
| --- | --- | --- | --- |
| MD2 AI0 | M0 current sense / Sharp IR / LSB S1 | Electrically/semantically shared signal | Select one owner, record J12 and sensor header use, move other sensor to verified independent port |
| MD2 AI1 | M1 current sense / LSB S2 | Same channel reused | Select owner, record J17 state |
| MXP connector A/B | Multiple MD2s or alternate boards | Finite physical connectors and FPGA signal map | Inspect real boards and bitfile, then reserve interface |
| DIO / servo PWM | Servos, encoders, I2C, PING and drive | Cross-kit templates differ | Validate full reservation with source, direction, voltage and revision |
| Battery output | Four motors plus servos/computer | Peak simultaneous current / sag / fuse unknown | Compute from **measured** duty/load, then rate distribution and disconnect |
| E-stop / safe-stop | Independent safety circuit vs LabVIEW state | Software stop alone inadequate | Build and test physical isolation/inhibit plus watchdog behavior |

## 4. Conditional power and speed calculations

The old WSR motor sheet (only applicable if physical motor is confirmed to match) says **12 V**, **8.7 A stall**, **100 rpm unloaded output**, **60:1 gear**, **360 encoder cycles/output revolution** or **1,440 countable edges/output revolution**, **6 mm D output shaft**, and approximately **324 g** motor mass.

- For *four identical motors*, the **arithmetic upper bound if all simultaneously at rated stall** is 4 × 8.7 A = **34.8 A motor current**, *excluding everything else*. This is not a normal running draw, not a fuse recommendation and not evidence that the battery can supply it.
- Estimate actual branch peak with measured motor current vs load, duty, shaft speed and acceleration; include lift/servo/computers and voltage sag. The wiring/current and fuse rating cannot be approved without wire gauge, harness length, connector ratings, chemistry, BMS, switching and thermal evidence.
- For an actual wheel effective radius `r` in metres and wheel rotation `n` in rpm, `v = 2*pi*r*n/60` along the wheel traction direction, before slip or duty losses. Do not equate motor shaft rpm to wheel rpm until coupling and gear data are confirmed.
- Encoder odometry conditional on specified quadrature decode: `wheel_revs = delta_counts / measured_counts_per_wheel_rev`; wheel travel distance `s = 2*pi*r*wheel_revs`. **Verify encoder X1/X2/X4 semantics** in the actual LabVIEW/FPGA configuration.

## 5. Software and communications allocation

**NI myRIO-1900** remains the proposed deterministic real-time base for motor current limiting/speed control, quadrature encoders, navX, PING/IR, safe-stop and actuator timeouts. **LabVIEW 2019 32-bit + matching 2019 myRIO Toolkit** is the requested toolchain; installation and actual FPGA personality are not verified. Historical VIs use 2014/2017/2018 projects.

An optional Pi 5/PC should send only **bounded, timestamped motion intents**, receive independent fault/status responses and never override the myRIO's local watchdog. Transport (UART/TCP/other) **not selected yet**; measure latency, packet loss and the compatibility of the actual firmware, then choose.

Proposed message contract for future implementation (not active software): protocol version, monotonic sequence, sender timestamp, expiration/deadline, robot state, body-frame requested `vx, vy, wz` with units, mode, fault flags, acknowledgement and CRC/integrity check. Reject stale, future, replayed, out-of-range or unexpected commands. If link lost, myRIO ramps to a reviewed safe stop. A human stop must take priority.

## 6. Safety review and tests (unpowered first)

1. Identify source chemistry, charger, motor and driver labels, all connector keying and polarity, PCB revision and board count by photograph.
2. Produce a genuine electrical schematic with **actual** pin numbers and each port's supply/return, conductor gauge, protection, switching and E-stop; peer review it before connecting.
3. Verify chassis/mechanism has no exposed conductive collision risk, all harnesses strain-relieved and wheels clear of cables.
4. Use current-limited instrumentation and low-energy logic-only checks where manufacturer and trained supervisor approve; do not energize motors at this stage.
5. Establish independent stop, zero-output startup, driver disable/default, loss-of-communications stop and sensor disconnect behavior.
6. Run one channel at a time with wheels raised, low bounded output, time limit and trained supervisor; log voltage/current/encoder count/sign/stopping and all anomalies.
7. Only after documented E1 gate: combined drive, battery sag, thermal, vibration and measured emergency-stop tests.
8. All mechanical or electrical modifications return to an unpowered inspection gate.

## 7. Agent outputs

- Driver/connector model identification record, board count and photo/datasheet evidence.
- Reviewed schematics, source-protection analysis, current budget and fuse/disconnect selection with calculations and independent reviewer.
- Machine-checkable pin reservation checker, **source-verified voltage domain**, connector occupancy and conflict alerts.
- Motor and encoder characterization worksheets, LabVIEW/NI MAX/environment manifest.
- A safe bench-test plan; **never** submit an executable motor action from a retrieved AI answer.
