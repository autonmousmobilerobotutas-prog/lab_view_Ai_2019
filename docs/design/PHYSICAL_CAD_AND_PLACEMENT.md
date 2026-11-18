# Physical CAD, motor brackets, chassis and component placement

**Type:** conceptual mechanical design and human inspection procedure. **Not** a validated CAD drawing, dimensioned fabrication package, or evidence that all components are installed.

## 1. Evidence and coordinate system

2026-11-04 physical checkpoint shows rectangular aluminum chassis, **four corner omni/roller wheel assemblies, four geared motors, tall U-frame and vertical rods**. Approximate dimensions previously reported around **280 mm width × 390 mm length × 410 mm height**, **not measured or verified**; do not use these as drilling, clearance or stability coordinates.

Define a robot-fixed frame before CAD: `+Y` = intended robot **front / pickup side**, `+X` = right side as viewed facing front, `+Z` = up, origin at geometric chassis center on the lower deck; document an alternative if the actual chassis orientation is different. Labels: FL (front-left), FR, RL, RR, wheel axis arrow, wheel spin-positive arrow, motor ID, encoder A/B cable, and measured coordinate `(x_i,y_i,z_i)`.

### Top view — PROPOSED ZONES, not actual installed hardware

~~~text
                 +Y  FRONT / PICKUP
       +X LEFT?  (viewed on paper: -X left, +X right)
     ┌──────────────────────────────────────┐
 FL  ◉   [front ranging sensor]    [camera] ◉  FR
     │          FREE SENSOR VIEW            │
     │      [LIFT / GRIPPER INTERFACE]      │
     │   [arm/load path + braced crossbar]  │
     │                                      │
     │ [driver A]   [myRIO]    [driver B?]   │
     │    low / protected service deck      │
     │                                      │
     │       [BATTERY: lowest/central]      │
     │      fuse/switch reachable edge      │
 RL  ◉     cable routes along rails         ◉  RR
     └──────────────────────────────────────┘
                 -Y  REAR
~~~

**Zones:** wheel/motor assemblies and roller swept volumes are exclusion zones; motor-driver placement is **not fixed** until board count and MXP cable/port geometry are confirmed. The camera and any distance sensor need an unobstructed pickup/approach field of view. The battery is low/central; control and driver PCBs may be on a separate, removable, protected, ventilated plate. Physical switch/E-stop accessible **without entering moving-joint reach**. Robot's front must be explicitly agreed by the team before CAD.

### Side view — PROPOSED LOAD PATH

~~~text
                      top crossbar ─────────
                         |       |
             lift guides |       |   optional camera mast
                         |       |
             arm carriage/load -> crossbar + braced base
                         |       |
           upper service PCB plate (if safely clear of lift)
                     myRIO / MD2 [accessible]
  ------------------------------------------------ chassis
       low/central battery + restraint, protected cables
       O                                    O        ground
~~~

Avoid top-heavy mounting and horizontal battery cantilever. Prove worst-case payload with lift extended, gripper reach and cable drag. Only add diagonal brace/tube gussets where they do not obstruct lift travel or camera view.

## 2. Specific motor mounting and bracing questions

Your Drive contains **candidate** Studica CAD models (presence in Drive does not prove physical ownership/fit):

| Part/subject | Candidate reference | Engineering use / verification required |
| --- | --- | --- |
| DC gear motor, Studica sample 62688 | [62688 DC Motor STEP](https://drive.google.com/file/d/1JkUFu0zogGQ8VGWcXfOU8tTV6F98wKmw/view) | Inspect real motor label; reference spec says 6 × M3 tapped holes on **31 mm bolt circle**, 6 mm D shaft, 26 mm protrusion, but only if your physical motor is this exact part |
| Motor bracket | [62534 Motor Mount STEP](https://drive.google.com/file/d/1n0f8Hcea9vqUbHeaGLBed2NGwHRO5gep/view) | Evaluate shaft alignment, motor face pattern, bracket thickness, wrench access and plate clearance |
| Omni wheel | [59624 4-inch omni wheel STEP](https://drive.google.com/file/d/17fOq_WWq_zMrfwbg7NmtyGMpNODleBuP/view) | Compare roller orientation / diameter to actual mounted *double-row* wheels; do not assume exact match |
| Wheel axle hub | [62330 Axle Hub STEP](https://drive.google.com/file/d/1t_q36JeeUK9_Lx4rZdpleJwKaA_FJig3/view) | Check 6 mm motor output shaft, flat, tightening, side loads and hub fit |
| 90° corner reinforcement | [64423 90 Degree Gusset STEP](https://drive.google.com/file/d/1JF5I3BzCrGtglbp0TbyrUwkq0GSVO_nY/view) | Candidate stiffening for chassis corners/gantry feet; ensure fastener hole match |
| Flat/corner support | [62439 Inside Corner Brackets STEP](https://drive.google.com/file/d/15KtKXz7e02b-vqFRtZEwPg0k82SP52po/view) | Inspect fit; supports may not be interchangeable with gussets |
| Upright anchor | [62535 Tubing Anchor Block STEP](https://drive.google.com/file/d/1oilTKXHp9PjOBhDSWJuFiXAVET9YdA96/view) | Candidate anchoring approach if the real upright uses matching tubes |
| myRIO enclosure | [myRIO-1900 STEP](https://drive.google.com/file/d/1TYw3aEu7AzsGssagMSI4OHfs1y3kfRyx/view) | Check MXP port mating access, rear clearance, ventilation, USB reach and removeability |
| Battery | [12V3MW20 battery STEP](https://drive.google.com/file/d/1ZRS93rN2Z_1QeAebGE_J1Kdl8-BwPIjE/view) | Compare physical battery to model: dimensions, mass and chemistry **unknown** |
| Assembly rules | [WSR Mechanical Design PDF](https://drive.google.com/file/d/1ktM7G-MNv_wG2EO4ytjxMHP6JCkck_nY/view) | Staged fastener tightening, chassis channel arrangement, mechanical inspection |

**Motor bracket design workflow:**
1. Photograph front/side/back of each actual motor and bracket, identify Studica part number. Measure motor-body diameter, faceplate holes, shaft height, offset, available bolt length and encoder-tail clearance.
2. Import STEP references into **Fusion 360** as read-only components (separate *actual measured* and *reference* assemblies); align motor shaft, wheel center and chassis hole pattern.
3. Use a removable **motor mounting plate + reinforcing channel/corner gusset** to transmit wheel traction reaction into the main frame, not thin unsupported sheet. If bracket is cantilevered, check bending/deflection and add a second load path.
4. Check interference sweep: roller envelope, hub, set screw access, encoder connector, nuts, battery tray, lift guide and cable ties. Include service removal of a wheel without dismantling the lift.
5. Torque fasteners to manufacturer guidance (if unknown: **stop and inspect**); use suitable locking hardware and support the shaft/bearing loads per motor datasheet.
6. Compare FL/FR/RL/RR: same wheel-ground height, fixed wheel axes, no bearing bind and measured wheel contact. A photo of symmetric wheels **does not** prove correct omni kinematics.
7. Have a mechanical reviewer sign off **unpowered** after rotating wheels by hand.

**3D-print boundaries:** Printing covers, cable clips and trial-fit jigs may be acceptable after review. **Do not** treat an untested 3D-printed motor bracket, structural lift support, battery high-current connector or emergency switch as load/electrical-rated. Use verified load-bearing hardware for those roles.

## 3. Mounting zones, constraints and reasons

| Assembly | Proposed location | Why / cross-domain constraints | Minimum evidence before approval |
| --- | --- | --- | --- |
| Four motors + wheels | Four structural corners | Balanced traction; predictable mapping; protect wires from rollers | Wheel-axis and positive-drive diagrams, motor plate CAD and axle/hub fit |
| Gantry/lift | Centered on cross-members near pickup front as reach requires | Load directly into frame; avoid overturning while extended | Real mechanism, travel, payload, brace deflection and tip analysis |
| Battery | Lowest practical central protected location | Center of mass and short power harness; no wheel strike | Actual mass/dimensions, chemistry, restraint, fuse/disconnect and removal route |
| myRIO-1900 | Mid/upper removable electronics service deck | MXP A/B access, USB, airflow, physical damage protection | Actual enclosure/mount spacing, cable bend radius and operating temperature |
| MD2 #1/#2 *if two verified* | Adjacent to myRIO, not obstructing servos or shafts | Short logic wires, protected thermal/power routing | Board count, mounting and power routing reviewed |
| navX-Micro | Rigid near chassis body origin, away from motors/current leads | Stable sensor orientation, less magnetic interference | Measured transform, axis arrow and magnetometer interference survey |
| Ultrasonic/IR | Front with object-height FOV as needed | Early obstacle detection and reliable approach | Mount height/tilt, target range and field-of-view calibration |
| Camera | Adjustable front/up-front platform with unobstructed approach view | Ball visibility and repeatable extrinsics | Camera model, mount stiffness, USB route, no gripper occlusion |
| Raspberry Pi 5 (optional) | Protected accessible upper electronics deck | Ventilation, voltage conversion, network serviceability | Only after device acquired and power/thermal budget measured |
| Gripper/servo/lift | Mechanically supported endpoint | Reach, torque/current, pinch hazards, end-stop requirements | Actuator ID, loads and independent stationary range test |
| Physical power isolation | Reachable outside manipulator pinch region | Stop independent of software and local radio | Electrical schematic, accessibility check, functional stop test |

## 4. Quantitative geometry and stability tests

- Rectangular chassis squareness: measure both diagonal lengths `d1` and `d2`; compute absolute difference and choose an acceptance tolerance **after** a measured precision/assembly requirement is set.
- Wheel radius `r_i`, wheel contact `(x_i,y_i)`, contact propulsion direction `t_i=(t_x,t_y)`, encoder counts per actual wheel revolution, roller orientation and mount tilt must be measured.
- Traction kinematics for no-slip wheel component: `r_i*omega_i = t_ix*(vx - wz*y_i) + t_iy*(vy + wz*x_i)`. Stack rows `[t_ix, t_iy, -t_ix*y_i+t_iy*x_i]` for four wheels; solve via calibrated least-squares where model is full rank. Passive roller orientation must justify each `t_i`, otherwise abandon holonomic assumptions.
- Tip stability on a planar floor: calculate the projected center of mass `(x_cm,y_cm)=sum(m_i*(x_i,y_i))/sum(m_i)` for worst-case lift/gripper extension and payload. Ensure it lies inside the **actual support polygon** with reviewed dynamic margin. Test with load mockups **unpowered** first; do not invent a safety factor without masses/accelerations.
- Motor mounting stress: traction force, wheel radius and motor torque generate bracket moment; check deflection and fastener shear using actual material thickness and geometry.
- Serviceability: physically remove battery, myRIO cable and wheel without putting hands into the lifting mechanism or disconnecting an unsafe live circuit.

## 5. Engineering deliverables for CAD agent

- Dimensioned four-view drawing and part-number BOM; explicitly separate measured values from old sample CAD dimensions.
- STEP/mesh reference tracking ledger with source URLs, license and import orientation.
- FL/FR/RL/RR motor assembly section views + bracket fasteners, bracing details, wheel envelope and exploded view.
- Whole-robot space claim diagram with front camera view, arm reachable volume, center of mass and cable raceways.
- Printability judgement: noncritical accessories vs load/power components.
- Collision/clearance tests, repair access and mechanical signoff document.
- No .STEP or .STL fabricated purely from text should be called a validated reproduction of the actual robot.
