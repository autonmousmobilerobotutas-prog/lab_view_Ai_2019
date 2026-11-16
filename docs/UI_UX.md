# User interface and interaction design

## UI principles

- Nigel-like *workflow* with an original visual design; no copying NI branding or claiming affiliation.
- Show what the AI will create **before** touching the project.
- Separate success states for spec, native generation, functional tests and robot safety.
- Preserve original project files and let users inspect failures.
- Accessible keyboard controls; errors never conveyed solely by color.

## Desktop wireframe

~~~text
┌─────────────────────────────────────────────────────────────────────────────┐
│ LabVIEW AI Copilot 2019       Offline ●   LabVIEW: Unverified     Settings │
├─────────────────┬──────────────────────────────────┬───────────────────────┤
│ Project Library │ Chat / Plan Review               │ Build & Verification  │
│ > My Computer   │ > Create a VI for A+B             │ Target: My Computer   │
│ > myRIO-1900    │ Planned: 2 controls, Add, Sum     │ Spec: v1              │
│ > Verified VIs  │ [View graph] [Approve]            │ Status: Draft         │
│ > Generated     │ [Prompt input...]                │ [Logs] [Open VI]      │
├─────────────────┴──────────────────────────────────┴───────────────────────┤
│ Build-only. Generated code is never auto-deployed to physical motors.       │
└─────────────────────────────────────────────────────────────────────────────┘
~~~

## Screens

1. First-run preflight: LabVIEW version, scripting availability, Ollama, model, folders.
2. Main chat and project explorer: target selection, prompt, source references.
3. Plan review: graph outline, known node list, types and dependencies.
4. Build progress: queued / building / native validation / success / failure.
5. Output inspection: file path, result report, detected errors, open in LabVIEW.
6. Settings: local model, workspace path, retention and verified hardware profiles.

## User journeys

### Simple VI
Select Host → write prompt → review plan → approve → validate JSON → native builder → inspect .vi → manually run test.

### Robot VI
Select myRIO project → inspect available packages/profile → prompt → show missing details → validate/simulate → generate **build-only** copy → separate supervised hardware test approval.

### Failure
Show original prompt, exact rejected node/port/target, troubleshooting advice and a "Revise plan" action. Never claim a native VI exists when only the candidate JSON exists.
