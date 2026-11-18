# VI Copilot implementation roadmap and milestones

**Broader scope:** This is the original **LabVIEW VI subproject roadmap**. For the entire robot assistant (hardware, mechanics, myRIO, navigation, sensors, vision, documentation) use [Full-stack robot assistant roadmap](ROBOT_ASSISTANT_UPGRADE_ROADMAP.md). The NI native builder remains an unverified gate.

The project is **design-stage**. Milestones have acceptance gates rather than invented completion dates.

## M0 — Native viability proof (highest priority)
Verify Windows, LabVIEW 2019 32-bit, VI Scripting option, Real-Time/myRIO Toolkit, Studica installed packages. Manually construct an in-LabVIEW BuilderProbe.vi to create Add_Two_Numbers.vi. Reopen and run 2+3=5; capture exact scripting methods, errors and screenshots.

**Gate:** Real editable host VI is loadable and functionally tested. Without this, stop and reassess.

## M1 — Deterministic builder
Implement JSON Schema + semantic validation, local job dispatcher, create control/indicator/function/wiring actions for a tiny node allowlist, and native readback diagnostics.

**Gate:** Basic Add and Boolean test VIs work independently of any AI.

## M2 — Local AI integration
Install Ollama and evaluate licensed local model on current computer. Retrieve permitted docs, constrain model output to IR schema, provide source references and clear error recovery.

**Gate:** End-to-end offline prompt→valid spec→native VI for basic tasks.

## M3 — Desktop UI
Build PySide6 onboarding, chat, explorer, plan approval, job progress, error review and artifact opening.

**Gate:** Another student can complete the demonstration without command-line interaction.

## M4 — Verified robot templates
Inspect actual Studica subVIs/connectors in LabVIEW, install verified node registry and hardware profile, generate a build-only VI for myRIO.

**Gate:** Correct target, resolved dependencies, manually reviewed logic; not automatic robot motion.

## M5 — Inspection and copy-based edits
Inspect existing VIs, explain errors based on native results, version changes and offer safe rollback.

**Gate:** Revised copy loadable, testable, original unchanged.

## Team ownership (three students)

- **Member A:** Python UI, Ollama adapter, RAG and job persistence.
- **Member B:** LabVIEW scripting, native builder, dependency analyzer.
- **Member C:** Robot-specific node registry, electronics safety, hardware verification and QA.

All members jointly approve IR contracts, code reviews and milestone evidence. Definition of done includes tests, reproducibility, documentation, no secrets and no false success claims.
