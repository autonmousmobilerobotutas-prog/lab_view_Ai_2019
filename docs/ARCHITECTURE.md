# System architecture — logical and deployment design

## Architecture decision

**Local-first modular monolith (Python) + separate native LabVIEW 2019 builder process.** The model proposes a *declarative graph*, and only allowlisted native LabVIEW operations produce .vi files.

## Component map

~~~mermaid
flowchart TD
  U[Team user] --> UI[PySide6 Chat and Project Explorer]
  UI --> ORCH[Prompt orchestrator and planner]
  KB[(Verified documents / node catalog)] --> ORCH
  ORCH <--> LLM[Local Ollama model]
  ORCH --> IR[VI Spec JSON]
  IR --> VAL[Schema, graph, target, safety validator]
  VAL -->|approve| Q[Durable local job queue]
  Q --> BUILDER[Dispatcher.vi and Builder.vi in LabVIEW 2019]
  BUILDER --> OBJ[Native front panel and block diagram]
  OBJ --> CHECK[LabVIEW reopen / inspect / test]
  CHECK --> REPORT[Result manifest and evidence]
  REPORT --> UI
~~~

## Components and responsibility

| Component | Responsibility | Trust boundary |
|---|---|---|
| Desktop UI | Chat, target, plan approval, files, reports | Never executes model text |
| Orchestrator | Classify requests, assemble context, draft candidate plan | Model output untrusted |
| Knowledge service | Retrieve source snippets, verified templates and node registry | Documents cannot issue commands |
| IR compiler | Canonical, versioned program graph | Only known IDs and node keys |
| Semantic validator | Types, graph, ports, target, dependencies, path safety | Reject invalid plan |
| Job service | IDs, atomic writing, queue, retry/status | Files confined to workspace |
| LabVIEW dispatcher | Accept validated jobs, call builder | Only allowlisted operations |
| VI Builder | Construct actual nodes/wires with VI Scripting | Never parses general scripts |
| Inspector | Read back VI, dependencies, errors | Never asserts hardware success |
| Local metadata DB | Job and provenance history | No secrets in logs |

## Generation sequence

~~~mermaid
sequenceDiagram
  actor User
  participant UI as Desktop UI
  participant AI as Ollama + Retrieval
  participant V as Validator
  participant Bridge as Job Bridge
  participant LabVIEW as Builder.vi
  User->>UI: Prompt + target
  UI->>AI: Contextualized request
  AI-->>UI: Planned graph + references
  User->>UI: Approve
  UI->>V: Typed IR
  V-->>UI: Valid or detailed rejection
  UI->>Bridge: Save approved job atomically
  Bridge->>LabVIEW: Dispatch
  LabVIEW->>LabVIEW: Create native VI in staging
  LabVIEW->>LabVIEW: Reopen and inspect
  LabVIEW-->>Bridge: Report / error / output path
  Bridge-->>UI: Result to review
~~~

## Deployment

The Python app, Ollama process, knowledge index and LabVIEW 2019 all run on the same Windows workstation. Use a controlled private workspace, not Google Drive as the live build directory. Future network transport is optional, not part of MVP.

## Reliability

Write request/result JSON to temporary files then atomic-rename. One builder worker initially to avoid LabVIEW reference races. Reconcile jobs after crashes. Build to staging and publish only after native verification. Keep original VI binaries immutable. Close VI Server references in all exit paths. Avoid inferring build success from mere file existence.

## Important compatibility boundary

Proof in LabVIEW 2019 32-bit is required for every approved VI Scripting operation. Generic LabVIEW scripting documentation is not evidence that all methods work in the team's installed edition, myRIO target or FPGA context.
