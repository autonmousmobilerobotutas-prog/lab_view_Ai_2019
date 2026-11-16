# LabVIEW AI Copilot 2019

**Status: Design specification (no executable VI generator yet)**  
**Date:** 2026-11-16  
**Goal:** A local-first, zero-additional-subscription-cost AI assistant for generating, explaining, inspecting and eventually editing native LabVIEW 2019 VIs, with NI myRIO-1900 and Studica robotics support.

> Independent student project inspired by the idea of prompt-driven LabVIEW assistance. Not affiliated with NI, Nigel AI or Studica.

## What we are building

A Windows desktop companion that accepts a request such as:

> Create a VI with two numeric controls and a numeric indicator that displays their sum.

It retrieves approved LabVIEW documentation and function metadata, asks a **local** model to propose a constrained VI specification, validates it, and asks an **in-LabVIEW VI Scripting builder** to create a real `.vi`. No AI-generated executable code or physical motor command is run without validation and appropriate approval.

```mermaid
flowchart TD
  U[User in PySide6 desktop UI] --> O[Prompt orchestration]
  K[(Local reference knowledge / node catalog)] --> O
  O <--> L[Ollama local LLM]
  O --> S[Versioned VI spec JSON]
  S --> V[Schema / type / dependency / safety validation]
  V -->|Approved| B[Local job bridge]
  B --> G[Builder.vi in LabVIEW 2019]
  G --> F[Native .vi and build report]
  F --> Q[Structural and functional verification]
  Q --> U
```

## Project status

- **Designed:** System boundaries, components, IR/schema v1, job protocol, security model, UI, test plan, robot adapters and milestones.
- **Confirmed from project references:** Native `.vi` / `.lvproj` examples and Studica resources are present in the team's Google Drive; this does not mean they have been opened or tested in LabVIEW 2019.
- **Not yet verified:** Actual LabVIEW 2019 scripting support and runtime behavior on the development PC, installed dependencies, model hardware, and generated-VI validity.
- **Not implemented:** Desktop application, model integration, LabVIEW builder, runtime inspection, autonomous code repair.

## Documentation map

| Document | Purpose |
| --- | --- |
| [Requirements](docs/REQUIREMENTS.md) | Functional and nonfunctional requirements / acceptance criteria |
| [Architecture](docs/ARCHITECTURE.md) | Modules, boundaries, component interactions and flows |
| [UI/UX](docs/UI_UX.md) | Screens, behavior and user journeys |
| [VI specification](docs/VI_SPECIFICATION.md) | Versioned intermediate representation and node contract |
| [Integration protocol](docs/INTEGRATION_PROTOCOL.md) | File-based Python ↔ LabVIEW bridge contract |
| [Project knowledge](docs/DATA_AND_KNOWLEDGE.md) | Trusted source inventory, ingestion and local RAG |
| [Robot adapters](docs/ROBOT_INTEGRATION.md) | myRIO, Studica, motor safety and compatibility |
| [Security](docs/SECURITY_AND_PRIVACY.md) | Trust boundaries, no automatic motor deployment |
| [Tests](docs/TEST_STRATEGY.md) | Evidence and milestones for reliable generation |
| [Roadmap](docs/ROADMAP.md) | Implementation work packages and gates |
| [Risks](docs/RISK_REGISTER.md) | Known blockers and mitigation |
| [Local setup](docs/SETUP_AND_COMPATIBILITY.md) | LabVIEW 2019 compatibility preflight |
| [Design decision records](docs/adr/) | Rationale behind architectural choices |
| [References](docs/REFERENCES.md) | Official technical documentation |
| [Publishing](PUBLISHING.md) | How to publish this Git repository to GitHub |

The schema lives at [`schemas/vi-spec.v1.schema.json`](schemas/vi-spec.v1.schema.json), with a non-executable example in [`examples/add-two-numbers.v1.json`](examples/add-two-numbers.v1.json).

## Proposed stack

- Python 3.11+ (compatibility of final Python dependencies still to be tested on target PC)
- PySide6 community edition (comply with its LGPL/GPL terms)
- Ollama and an appropriately licensed, hardware-compatible *local* model, chosen after benchmarking
- Pydantic/JSON Schema for generated spec validation; SQLite for metadata; optional local search index
- LabVIEW 2019 (32-bit for the 2019 myRIO Toolkit) and VI Scripting
- Git for history; private GitHub repository; no proprietary NI/Studica binaries committed

**Cost boundary:** We will use free programming tools and an existing legally licensed LabVIEW installation. LabVIEW itself is not free and the design does not grant a license.

## Getting started

1. Review the [architecture](docs/ARCHITECTURE.md) and [open decisions](docs/OPEN_QUESTIONS.md).
2. Perform the [LabVIEW preflight and proof of concept](docs/SETUP_AND_COMPATIBILITY.md).
3. Agree on the v1 spec contract before implementing the GUI or AI model.
4. Keep private source files and PDFs **outside** this repository unless redistribution is explicitly authorized.
5. Move to implementation only when [M0 acceptance](docs/ROADMAP.md) is evidenced.

## Design review

Use [`docs/DESIGN_REVIEW.md`](docs/DESIGN_REVIEW.md) for a formal team sign-off.

## License

No license has been selected for project-authored source. Repository is intended to be private pending team agreement on permissions, third-party notices and redistribution. This does not change licenses of referenced LabVIEW, NI, Qt, Studica or model software.

## Development with three specialized agents

**If you are starting coding on Omarchy or Windows**, first read [AGENTS.md](AGENTS.md), then [Three-agent launch plan](docs/agents/START_HERE.md) and [Development environment setup](docs/DEVELOPMENT_SETUP.md).

The team works in three isolated Git worktrees: AI/Core, LabVIEW Bridge, and UI/QA. Their [ready-to-copy prompts](docs/agents/START_HERE.md) define exclusive ownership and shared contracts. The repo now provides a cross-platform Python package scaffold, a [setup script for Omarchy](scripts/setup_omarchy.sh), a [Windows PowerShell setup](scripts/setup_windows.ps1), a simple [doctor check](scripts/doctor.py), and a starter contract test. These **do not implement the native LabVIEW VI builder yet**.

Linux supports offline planner/UI and MOCK_ONLY bridge tests. **Actual LabVIEW 2019 VI Scripting remains Windows-only and blocked until the M0 native proof passes.**
