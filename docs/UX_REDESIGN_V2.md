# LabVIEW AI Copilot 2019 — UI/UX Redesign V2

**Status:** Proposed design, not an implemented UI.
**Basis:** Code inspection of Agent C PR #3 at commit 7cb7801; screenshots were not available to inspect directly.
**Target:** Professional desktop developer experience on Omarchy and Windows, with native VI generation reserved for verified Windows LabVIEW 2019.

## Problems identified in the current code

- The header displays multiple verbose status labels in addition to main controls.
- The three simultaneous panes show an abundance of group boxes, status forms, a validation ladder, files, and diagnostics.
- The primary task — describe a VI, review a plan, approve a build, inspect result — competes with debugging information.
- The UI uses its own demo ports unless shared factories exist. It must never misrepresent demo status as integration.

## New layout

    ┌───────────────────────────────────────────────────────────────────────────────────────────────┐
    │  LabVIEW AI Copilot      [My Computer ▼]          [Local / Mock]       [Settings]             │
    ├────────────────────┬────────────────────────────────────────────┬───────────────────────────┤
    │ Workspace          │ Chat & plans                               │ Inspector                 │
    │                    │                                            │ [Plan] [Tests] [Files]    │
    │ + New session      │ What would you like to build?              │                           │
    │ Recent             │                                            │ Name: Add_Two_Numbers    │
    │ Projects           │ [Add 2 numbers] [Explain a VI]             │ Target: Host              │
    │ ▸ My Computer      │                                            │                           │
    │ ▸ myRIO            │ You: Create a VI adding two inputs         │ Controls: A, B            │
    │ Templates          │ Assistant: Validated plan ready            │ Indicator: Sum            │
    │ Sources            │ [Review plan] [Approve]                    │                           │
    │                    │                                            │ Logical graph preview     │
    │                    │                                            │ A ─┐                     │
    │                    │                                            │    Add ── Sum             │
    │                    │                                            │ B ─┘                     │
    │                    │ ┌──────────────────────────────────────┐   │                           │
    │                    │ │ Describe a LabVIEW VI...         Send │   │ Diagnostics (expand)      │
    │                    │ └──────────────────────────────────────┘   │                           │
    ├────────────────────┴────────────────────────────────────────────┴───────────────────────────┤
    │ Local planner · Native builder unavailable on Linux · Builds require explicit approval       │
    └───────────────────────────────────────────────────────────────────────────────────────────────┘

This is a conceptual logical graph, never a screenshot or reconstruction of a real NI block diagram.

## Component specifications

| Area | Priority | Behavior |
| --- | --- | --- |
| Top bar (~56px) | P0 | Product, target selector, one concise capability status, settings |
| Left sidebar (220–260px) | P0 | Projects and sessions, collapsible/resizable |
| Conversation center | P0 | Largest area; clear messages and persistent composer at bottom |
| Plan review card | P0 | Objective, control/indicator/node summary, warnings and provenance |
| Right inspector (320–380px) | P0 | Collapsible tabs: Plan, Validation, Artifacts |
| Footer (~30px) | P0 | Quiet local/native capability and job status |
| Logical graph preview | P1 | Read-only rendering from validated IR, clearly labeled logical |
| Templates and empty states | P1 | Example prompts limited to genuinely supported operations |
| Settings | P1 | Theme, workspace, optional Ollama model (never silently enabled) |

## Visual design tokens

- Centralized Qt theme/QSS, not scattered per-widget styles.
- Follow OS dark/light theme, optional explicit override; store safe UI preferences through QSettings.
- Restrained neutral surfaces, one accessible blue/teal accent, consistent borders and visible focus.
- Product title 18–20 px; body 13–14 px; labels 12–13 px; monospace for specs/logs.
- 8 px spacing grid; common control heights 36–40 px; readable long text.
- Make minimal state indicators meaningful rather than filling the UI with badges.
- At 1280×720, no clipped primary action or hidden composer. Also test 1440×900 and 1920×1080 with high DPI.

## Interaction design

1. **Empty:** Welcome screen and realistic Add VI example; clearly explain Linux planning/mock restriction.
2. **Planning:** Background worker, localized loading indicator, cancel remains software-only.
3. **Valid plan:** Compact plan card, clear review details; explicit approval checkbox remains required.
4. **Blocked plan:** Visible explanation and revise action, never buildable.
5. **Building:** Inline progress card; right inspector shows details on demand.
6. **MOCK_ONLY:** Plain statement: simulation only, no native .vi was created.
7. **Native unavailable:** State exact requirement: Windows + working LabVIEW 2019 VI Scripting + M0 validation.
8. **Model unavailable:** Distinguish Ollama service status from the planner selected; template fallback is not AI inference.

## Non-regression and accessibility

- Preserve PlannerPort and BuilderPort and explicit approved=True invocation only after consent.
- Retain validation errors, provenance, audit data and background workers.
- Reset approval after prompt, target or spec changes.
- Keep plan-only, mock-only, native-build, loadable, runnable and hardware-tested distinct.
- All inputs remain plain text and untrusted; no user/model text interpreted as commands.
- Keyboard navigation and Ctrl+Enter / Ctrl+Shift+Enter; visible focus and screen reader accessible names.
- No motor actuation, flashing, paid cloud API, proprietary icon assets, or fake VI visuals.

## Acceptance criteria

- New user can complete Add request → inspect valid plan → approve → interpret MOCK_ONLY without instruction.
- UI clearly reports which actual PlannerPort and BuilderPort it is using.
- At 1280×720, composer, navigation and approval remain accessible.
- Inspector tabs and sidebar collapse without losing state.
- Existing Agent C tests pass; add tests for theme, tabs, layout bounds, approval reset and status truthfulness.
- Manual screenshots at 1280×720, 1440×900 and 1920×1080 and Windows high-DPI when available.
- Changes pushed to Agent C branch and PR #3, not merged without review.
