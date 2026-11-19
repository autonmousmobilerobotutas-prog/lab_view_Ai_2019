# Whole-robot knowledge base — Studica / myRIO pick-and-carry assistant

This folder documents the **full physical robot**, not just LabVIEW AI example training.

**Structured packaged inventory:** [`src/labview_ai/robot/kit_inventory.json`](../../src/labview_ai/robot/kit_inventory.json)  
**Engineering architecture:** [`docs/FULL_STACK_ROBOT_ASSISTANT.md`](../../docs/FULL_STACK_ROBOT_ASSISTANT.md)  
**Physical baseline:** [`docs/ROBOT_HARDWARE_BASELINE.md`](../../docs/ROBOT_HARDWARE_BASELINE.md)  
**Delivery plan:** [`docs/ROBOT_ASSISTANT_UPGRADE_ROADMAP.md`](../../docs/ROBOT_ASSISTANT_UPGRADE_ROADMAP.md)  
**LabVIEW example research:** [`knowledge/datasets/myrio_labview`](../datasets/myrio_labview/README.md)

## Full robot development design

Use [complete kit assistance design](../../docs/design/START_HERE.md), [physical CAD/motor-bracket/placement](../../docs/design/PHYSICAL_CAD_AND_PLACEMENT.md), [MD2/power/I/O engineering](../../docs/design/ELECTRICAL_POWER_AND_IO.md), and [proactive assistant behavior](../../docs/design/ASSISTANT_BEHAVIOR_AND_UX.md). These files instruct future agents how to proactively explain **where, why and how** each kit component should be placed, wired, programmed, tested and documented, without pretending provisional assumptions are measured hardware facts.

## Why this matters

The assistant needs a **source of truth** for the robot: myRIO, MD2 hardware, motors and wheels, encoders, navX, range sensors, camera, upright/lift, gripper, wiring, toolkits, CAD, ROS/navigation and actual team testing. An LLM should never infer a board pin or claim working autonomy from a folder name or an old reference VI.

The current inventory includes:

- 23 component/software records; each has a source, model certainty, status and next action.
- 8 subsystem stage summaries.
- 19 evidence and technical source links, including **team Drive references**, NI, Studica and ROS documentation.
- A historical 424-file Studica resource audit summary which is clearly **not a validated training corpus**.

No binary VIs, vendor CAD files, licensed manuals, private photos, certificates, model weights or Drive contents are copied here.

## Try the actual implemented features

After editable install (`python -m pip install -e ".[dev]"`):

```bash
python -m labview_ai.robot status
python -m labview_ai.robot components
python -m labview_ai.robot find myrio
python -m labview_ai.robot find motor
python -m labview_ai.robot find navx
python -m labview_ai.robot subsystems
python -m labview_ai.robot gaps
python -m labview_ai.robot sources
python -m labview_ai.robot ask "How do I connect MD2 power?"
python -m labview_ai.robot ask "What is the status of my robot?"
```

**In the PySide6 desktop:** click **Robot kit** for a read-only component overview or type a hardware question and click **Ask robot**. The normal **Plan** button remains the LabVIEW VI-planning flow.

**These commands and UI controls are offline lookups, not an autonomous AI model.** The `ask` command provides deterministic, evidence-grounded status and next actions. It does **not** connect to your robot, generate native VIs, control hardware or read new Drive files.

## Grounded engineering answers

For local manufacturer PDFs, open **Research & Sources**, select an approved
file, and enter publisher, model and revision only when the document
supports them. Link a kit component to make the PDF available through
**Components → Local datasheets**. Search within the source library, open
the original page preview, or choose **Explain this section**. In Assistant,
use **Ask robot** with a prompt such as `Research: myRIO-1900 rev 376047C power
supply voltage range`. The PDF must already be imported.

The app stores PDF copies and search data in its private local data directory.
Remove a source in the library to remove its stored copy and index without
changing the original file. PDF citations use 1-based file page numbers,
which may differ from printed page labels. Image-only pages can be previewed
and have no searchable text until a text-bearing copy is supplied.

Milestone 2A adds a validated, packaged claim registry at
[`src/labview_ai/robot/knowledge_claims.json`](../../src/labview_ai/robot/knowledge_claims.json).
It records source IDs, evidence levels, applicability conditions, compatibility
checks, risks and next steps for the Studica drivetrain and structure, myRIO,
MD2, power, sensors, camera, and lift/gripper. Retrieval reads only this local
registry and the catalog; it never downloads a source body or treats a Drive
link as permission to ingest private content.

Part numbers such as 62534 and 62688 are marked as candidate references unless
the catalog explicitly says otherwise. A different physical label invalidates
candidate geometry. Logical MD2 mappings are not wiring approval, conditional
current arithmetic is not a fuse recommendation, and all physical performance
remains unknown until an independently reviewed test record exists.

The K01-K16 acceptance module exercises identity, placement, channel conflicts,
conditional power, version checks, privacy/safety refusals, navigation and
camera evidence gaps, and rejection of invented dimensions, pins and results:

```bash
python -m pytest -q tests/robot/test_acceptance_k01_k16.py
```

## Evidence policy

| Record state | Meaning |
| --- | --- |
| `observed_photo` | Component/structure visible in older prototype photos, not electrically tested |
| `user_reported` | Team says it has the part or subsystem, but it was not inspected or verified |
| `reference_located` | Older software/citation located, compatibility not proved |
| `target_stack` | Requested software baseline, installation not proved |
| `proposed` | Architecture option, not necessarily purchased |

All current `test_status` fields are `unverified` or `not_started`. The current validator **rejects** setting any component test to `passed` until a separate reviewed test-result system is implemented. Changing a JSON flag does not establish a test.

## Data maintenance

1. Verify physical board/motor labels with photos or measured datasheets.
2. Add permitted source links to `sources` (distinct ID and URL).
3. Update the component entry with measured model, known quantity and **new evidence**, never inferred pins or current ratings.
4. Run `python -m pytest -q tests/robot` and `python -m labview_ai.robot status`.
5. For actual hardware acceptance, create an independently reviewed, date-stamped TestRun (future feature); do not edit the current inventory to claim a pass.
6. Commit only metadata and curated publicly distributable documentation; leave hardware logs, private photos, vendor manuals and VI binaries in access-controlled team storage.

## Scope and next features

The project is evolving toward **one assistant** that can route a question across:

1. Hardware BOM, electrical power, pin mapping and safety.
2. Mechanical layout, Fusion 360 CAD, chassis geometry and lift/gripper.
3. LabVIEW VI troubleshooting, example learning and validated VI generation.
4. Sensor calibration, ROS 2 / Nav2 / SLAM readiness and Webots simulation.
5. Webcam/vision and ball-detection workflows.
6. Academic project logbook, report, presentation and release evidence.

The read-only inventory, validated local retrieval, query CLI and existing
desktop Robot kit / Ask robot controls are implemented. Milestones 2B/2C, a
wiring validator, measured CAD acceptance, the full ROS stack, native LabVIEW
generation and physical myRIO testing remain future work.
