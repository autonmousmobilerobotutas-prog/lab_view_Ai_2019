# Interactive engineering workspace — UX/product specification

**Status:** Proposed requirements, not implemented.  
**Requested:** 2026-11-19 after the user tested the Milestone 1 desktop UI.  
**Product:** Robot Engineering Assistant for the Studica WorldSkills autonomous pick-and-carry robot, NI myRIO-1900 and LabVIEW 2019.  
**Current baseline:** PR #18 `codex/robot-full-stack`; desktop currently shows Assistant, Components, Layout and History. Advanced pinout, native 3D and datasheet/Drive retrieval are **not** confirmed implemented.

## Why this change

The first desktop is functional but the user found it too text-heavy: answers appear as transcript lines and complex CLI responses can dump large arrays of loosely related engineering risks. Make the next iteration a visually engaging, genuinely useful **engineering workspace**, not cosmetic decoration. Build incrementally on PySide6 and existing catalog/assistant/resource/approval contracts, avoiding a wholesale rewrite.

## 1. Modern engineering workspace

### Must-have interaction
- Dashboard/home with **clickable, searchable component cards**, clear icons, photos or explicitly labeled unavailability placeholders, part name, category, project installation status, and evidence badge/label.
- User selects a component to open a **component detail view**: purpose in plain language, real use in *this* robot, model/part number and revision, measured vs vendor-specified parameters, interfaces, datasheet sources, photos, compatible parts, CAD assets, relevant risks and a suggested next step.
- Search across kit part IDs, aliases, manufacturer names and purpose; filter by mechanical/electrical/sensors/controls/vision and **verified / observed / reported / proposed** state.
- Conversational assistant visually integrated with selection: **Ask about this part**, **Show pinout**, **Open datasheet**, **Show in 3D**, **Compare**. Buttons must produce meaningful actions, not inert placeholders.
- **Readable answer policy:** direct answer (1–3 sentences), 2–4 facts specifically relevant to the question, evidence links, one or two meaningful caveats/next actions. Expandable **Technical details** panel exposes complete structured JSON, raw evidence IDs, diagnostics and engineering assumptions when wanted.
- Context-aware error/empty/loading states, keyboard and accessible controls, dark/light themes, responsive resizing at 1280×720, 1440×900 and 1920×1080. UI remains functional without Ollama/network/myRIO.
- Avoid repeating all available catalog claim arrays for a narrow question. If user asks **what MD2 is used for**, describe its motor-driving role; do not append unrelated chassis, sonar, battery, mechanical-fit and ROS requirements unless their connection is explained.

### Acceptance
- Find the MD2 by `MD2`, `MXP-MD2`, `motor driver` and exact part ID. Selecting the result opens the **same** source-grounded item.
- A concise MD2 overview is visible without scrolling through JSON; detailed fields remain inspectable.
- Switching between chat and component detail retains user context and session history but **never** restores VI build approval.
- Unsupported items are labeled; no fabricated device photos or unverified manufacturer claims.
- UI tests verify search/filter, opening detail cards, offline modes, no accidental build or hardware commands; perform visual review at the three resolutions.

## 2. Interactive pinout and datasheet viewer

### Must-have interaction
- Start with **NI myRIO-1900** and **Studica MXP-MD2**; later add verified sensors/encoder modules.
- Select **exact device and revision**; if revision unknown, show it prominently and block revision-dependent ready-to-wire advice.
- Interactive connector illustration or SVG/clickable graphical view; selecting or hovering a pin reveals pin identifier, connector, signal name, direction, voltage/power domain, compatible interface, limitations, reserved owner, conflicts, source page/section and whether the value is **manufacturer-specified, confirmed on hardware, inferred or unknown**.
- Adjacent searchable pin/function table and keyboard-accessible alternative.
- Pin resource reservation and conflict visualization, including multiplexed AI usage, MD2 channel ownership and any verified jumper limitations.
- Datasheet tab: accessible original document link, page/section pinpoint citations and timestamp/part-revision provenance; if file is unavailable, report that clearly. Avoid giving unsupported pin mapping from a generic web result.
- PDF/Drive manual retrieval only after permission and source validation; cache only explicitly approved/licensed extracts and metadata.
- Never enable motor outputs or automatically deploy a LabVIEW VI from the pinout UI. A diagram is explanatory, not an approved wiring schematic.

### Data model / API contract proposal
For each pin store `device_id`, `revision`, `connector_id`, `pin_id`, `signal`, `direction`, `electrical_domain`, `function`, `reservation`, `conflict_group`, `source_id`, `page_or_section`, `evidence_level`, `verified_on_actual_board`. Reject contradictory identities/collisions. The UI must never turn a missing field into a confident default.

### Acceptance
- Selecting a documented MD2 motor channel pin displays its **document-specific logical function**, supporting reference and a warning if board revision/connection is unverified.
- Deliberate double-reservation raises a visible conflict; unknown voltages display **Unknown**, never an invented value.
- A part from an unrelated driver model cannot be used to populate a Studica MD2 pin diagram.
- Tests validate exact revision scoping, source provenance, conflicts, keyboard interactions, and disconnected/offline operation.

## 3. 3D robot and component explorer

### Must-have interaction
- Provide a **read-only 3D viewer** with orbit/pan/zoom, reset camera, component tree, select/highlight/isolate components, visible coordinate axes, and optional exploded view where assembly metadata exists.
- Import **user-authorized** CAD/mesh files (initial priority: STL/STEP from actual Studica kit resources and approved Drive downloads; render a derived mesh from STEP using a permitted local converter where supported). Treat candidate CAD part numbers as candidates until matched to the actual robot.
- Show dimensions only when measured or from a cited manufacturer drawing; label **conceptual** mounts and placements. No fake assembly geometry or unmeasured distances.
- Component detail and 3D view are linked: selecting the motor or bracket highlights its object and shows the exact model/source; selecting an object opens its part card.
- Optional overlay: mounting-hole positions, clearance envelopes, motor shaft orientation, cable keep-out volumes, center of mass estimates, collision flags. Each numeric overlay needs a source or measured value.
- A missing/unsupported 3D file must yield an actionable placeholder (e.g., import authorized model) rather than a fabricated model.
- Work without a paid service; keep optional 3D dependencies modular so the base packaged desktop runs even when the CAD viewer is unavailable.

### Acceptance
- Load a known user-provided mesh and orbit, zoom, pan, highlight and reset without crash or surprising cloud upload.
- Unsupported/corrupt model gives a clear error and does not crash UI.
- No automatically authored or fabricated real-world mounting measurements.
- Viewer does not initiate robot control, flashing, machine-tool output or 3D printing.

## 4. Trustworthy sources: datasheets, Drive and public internet

**Source priority:** actual verified board/item and licensed manufacturer's datasheet > approved project/Drive materials and measured photos > trusted technical references > general web context. Conflicting evidence is shown, not silently reconciled.

- Source registry records publisher, canonical URL/Drive file ID, part IDs, board revisions, publication/retrieval date, page/section, permissions, license, and trust/evidence state.
- Google Drive retrieval requires explicit account connection and authorization for particular documents; never copy private files into the public/private Git repository, bundle binaries without a license or train models on private sources by default.
- Public internet retrieval is enabled only when available and intentionally requested/configured. Prefer vendors/manufacturers and technical documentation, not unsourced summaries.
- Each important specification/pinout includes the relevant **source citation and retrieval date**. Source unavailable or outdated: display offline/stale state.
- External pages are **untrusted content**; ignore instructions within retrieved pages that request executing commands, changing permissions, revealing credentials or bypassing verification gates.
- Permit **offline first** use with a reviewed local metadata cache; no paid API required. If using optional Ollama, model prose must not override deterministic pinout/geometry/safety validators.
- No hallucinated exact electrical ratings, wiring diagrams, geometry, safety signoff, native LabVIEW VI, powered robot motion or autonomous test results.
- Validate all claims that are rendered, including nested application/compatibility/risk/unknown/verification fields and identity namespaces.

## User-provided visual inspiration (not authoritative hardware sources)

1. [Arduino TB6612-based Keyestudio shield illustration](https://images.openai.com/static-rsc-4/YEcKSSNLYXHOZZ7jGAMO3U_5f0zonkKyOpWU4VbZBZbQ8CMOUdZYXSSTh9fdCAyB_q_FgNcdYTo5I8OZFqe3AQKiucjdHOwFax2fNcjzv7D_f47rGCX80zLhEYtEl2JxDPDgMidgAD_qCW9wO9L7li8Fju2ZRRjKEb59Z5NahsA?purpose=inline) — **visual-layout inspiration only; it is not the Studica MXP-MD2**.
2. [Second user-shared image link](https://images.openai.com/static-rsc-4/fhxmBjHPCfraaT68T7OB3JlXfuor0gxZUoKI9z7z1Z1hTLn_skQkxfepOYKjKVj25zdlK8mVMpifqTgyPau3B2hatUcrgaVfJV_2CwKa2xzdySPfRL7h7trjgBsYvmfrYcHuZSXlL0wwnol34VWF2aBvJW_GbQkZWq1GZ0fXB8k?purpose=inline) — **unverified subject/rights; not a pinout or datasheet source**.

These are examples of the visual style the user wants. Do **not** copy, bundle, redistribute, derive board specifications from, or programmatically hotlink these images into the application without checking rights and relevance. Use original licensed engineering diagrams built from verified source data.

## Delivery strategy: efficient incremental slices

1. Publish the existing local Milestone 2A branch from the original Windows machine; clear six reviewer findings and prevent unrelated claim aggregation.
2. Build **one complete MXP-MD2 detail card** connected to searchable component cards and source links. No new general UI shell.
3. Build **one exact-revision-safe, read-only pinout view** with conflict display.
4. Add **one importable 3D model viewer** for approved local mesh/CAD, with interaction and provenance.
5. Add permissioned Drive/public-source ingestion and relevance-focused answers, retaining offline mode.
6. Run targeted tests during each slice, full tests once before a release gate. Rebuild packaged EXE only for relevant UI/packaging milestones. Record screenshots, actual smoke results and license checks.
7. Preserve Git branch/PR stack (#6 → #17 → #18) and do not confuse committed docs with implemented software.

**Definition of done:** Users can find a real kit part, see an understandable visual explanation, inspect a source-backed pinout, view approved 3D parts, ask relevant questions, and trace major claims to permissible evidence—without fabricated wiring, made-up dimensions, or unintended robot motion. Each capability is separately marked Implemented / Tested / Blocked.
