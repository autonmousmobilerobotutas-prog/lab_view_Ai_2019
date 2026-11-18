# Full-stack robot assistant — GitHub issue handoff

**Prepared on:** 2026-11-18. **State:** tasks created, NOT executed or assigned to external agents.  
**Dependency:** Full-stack feature baseline [PR #6](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/6) is unmerged. This detailed design is a stacked branch on top of it. Integrate/review base before agents implement the new modules.

## Prerequisite and implementation order

| Priority / owner | Task | Dependency | Source acceptance |
| --- | --- | --- | --- |
| **P0 / integrator** | [#7 Integrate baseline and run tests](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/7) | PR #6, full design review | Tests and reviewed base SHA |
| **P1 / physical team** | [#14 Measure real hardware and board identities](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/14) | Unpowered inspection only | Motor model and wheel-axis measurements, actual hardware identities |
| **K1 / knowledge agent** | [#8 Source ledger / kit retrieval](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/8) | P0; independent of hardware for static references | Grounded query, permission and conflict tests |
| **M1 / mechanical agent** | [#9 Brackets, motor braces and CAD-fit reasoning](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/9) | P0; actual final fit needs #14 | Geometry checks block on missing dimensions |
| **E1 / electrical agent** | [#10 MD2/driver ownership and power checker](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/10) | P0; real schematic signoff needs #14 | AI0/AI1 conflict, no invented fuse/pins |
| **U1 / UI agent** | [#11 Multi-domain whole robot explorer](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/11) | P0, K1 API proposal; can use fake ports first | UI tests, no build action on robot query |
| **N1 / navigation agent** | [#12 Wheel kinematics and ROS readiness](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/12) | P0; actual kinematics needs #14 | Rank/TF/sensor gaps tested, simulation only |
| **L1 / LabVIEW agent** | [#13 Real Windows LabVIEW 2019 M0](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/13) | Separate Windows 32-bit NI installation | Generate, reopen and functionally test VI with hash |
| **V1 / vision + manipulation** | [#15 Camera and pick/carry plan](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/15) | #14 camera/lift identity, N1 interfaces | Bench/simulation evidence and fault states |
| **D1 / academic and QA** | [#16 Evidence, logbook and report traceability](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/issues/16) | P0 and source register | No fabricated tests or claims |

## Agent coordination

- Each agent receives its own issue, prompt, exclusive paths and a reviewed base SHA. Start from [agent execution and ownership plan](FULL_STACK_IMPLEMENTATION_AGENTS.md).
- Existing A/B/C code ownership in `AGENTS.md` remains until lead changes it after reviewing the added specialist lanes.
- Keep each issue in one or more small PRs with the **specific acceptance test** and actual test output, not a sweeping unreviewed merge.
- Every hardware-affecting decision requires a real human mechanical/electrical review. An LLM's calculated recommendation is not authorization to build or energize it.
- Reconcile exact motor bracket, CAD, myRIO/MD2 and battery identities with the actual parts before promoting any physical acceptance gate.

## Completion checklist for the design package

- [x] Comprehensive mechanical/CAD motor-mount and component-placement plan.
- [x] Driver power, I/O and shared-pin reference constraints with unknown-board warnings.
- [x] Navigation/odometry/ROS 2, camera, lift and gripper design.
- [x] Proactive explanation samples and source/trust policy.
- [x] Local knowledge / RAG data strategy.
- [x] Machine-readable **concept-only** layout and JSON schema / design tests.
- [x] Separate agent prompts, ownership lanes and GitHub issues.
- [ ] Code/CLI/Qt tests run in a real development environment and evidence attached.
- [ ] Physical chassis/board revision and source data measured.
- [ ] Exact CAD manufacturing drawing, power diagram and native LabVIEW 2019 implementation reviewed.
- [ ] Full robot autonomy demonstrated under safety plan.

**This issue board represents planning readiness, not implementation completion.**
