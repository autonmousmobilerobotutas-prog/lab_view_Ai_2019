# Frozen integration contracts for all three agents

The canonical references are:
- schemas/vi-spec.v1.schema.json
- examples/add-two-numbers.v1.json
- docs/VI_SPECIFICATION.md
- docs/INTEGRATION_PROTOCOL.md
- src/labview_ai/contracts.py

## Boundaries

A: converts request to PlanResult and handles local knowledge/model. It never produces native .vi bytes.
B: accepts approved spec and creates a BuildResult; on Linux the backend is MOCK_ONLY and must NOT create a fake .vi.
C: builds UI around PlannerPort and BuilderPort, injected during construction. It may not depend on Windows-only packages or NI runtime for startup.

## Python contract

~~~python
from labview_ai.contracts import (
    GenerationRequest,
    PlanResult,
    BuildResult,
    PlannerPort,
    BuilderPort,
)
request = GenerationRequest(
    prompt="Create a VI to add two DBL inputs",
    target="host",
)
plan: PlanResult = planner.plan(request)
# UI displays plan and requires human approval; it never bypasses this gate.
if plan.status == "valid" and plan.spec is not None and user_approved:
    result: BuildResult = builder.build(plan.spec, approved=True)
~~~

The main UI thread must not block on model inference or builder calls. Agent C implements a background worker using Qt signals or equivalent.

## PlanResult validation state
- draft: model generated a candidate not yet validated
- valid: schema + semantic + registry validation passed
- blocked: rejected / missing required facts

A draft is **not buildable**.

## BuildResult state
- mock_only: simulated job report without native .vi
- queued / building: real job in progress
- completed: native builder finished (look at validation_level)
- failed / cancelled / blocked: explicit outcome

Native validation level is none, SPEC_VALID, BUILT, LABVIEW_LOADABLE, RUNNABLE, FUNCTIONALLY_TESTED, HARDWARE_VALIDATED, each supported by independent evidence. Never label mock_only as completed.

## Build authorization and safety
- BuilderPort.build(..., approved=False) MUST fail closed.
- The builder must require valid IR and matching registered nodes; do not rely on UI checks alone.
- Motor-related targets are build-only until a separate supervised hardware process exists.
- Native .vi binary generation and tests belong only on Windows with LabVIEW 2019 installed and verified.

## Job transport
- One durable job ID.
- Approved JSON manifest and spec live under workspace/requests/<id>/.
- Only relative paths inside configured workspace.
- Result manifest under workspace/results/<id>/.
- All writes via temporary file + atomic replace.
- Idempotency based on job ID.
- Unknown or unavailable builder: clear blocked/failed diagnostic, not a positive mock disguised as real.

## Contract changes
Agents may PROPOSE a contract change in their PR narrative, but must not commit changes to shared schema/contract paths. Lead reviews all affected agents, tests, migration notes and version change.