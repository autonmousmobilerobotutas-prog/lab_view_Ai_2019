# Risk register

| ID | Risk | Probability | Impact | Mitigation |
|---|---|---|---|---|
| R01 | LabVIEW 2019 scripting limitations | Medium | High | M0 proof on real PC |
| R02 | Wrong bitness/toolkit/Windows compatibility | Medium | High | Check installed versions |
| R03 | Missing Studica VIs/FPGA dependency | High | High | Inspect local package and connectors |
| R04 | Model invents functions or terminal names | High | High | Verified registry and schema validator |
| R05 | Valid-looking VI computes incorrectly | Medium | High | Native and functional testing |
| R06 | Local LLM too slow for hardware | Medium | Medium | Benchmark 3B/7B options |
| R07 | Unsafe physical actuator code | Medium | Critical | Build-only, E-stop and approval |
| R08 | Licensed manuals/binaries redistributed | Medium | High | Link, do not bundle |
| R09 | Original project overwritten | Low | High | Staging, immutable copies, Git |
| R10 | Full Nigel parity causes scope creep | High | Medium | MVP and phase gates |
| R11 | Local bridge hangs/crashes | Medium | Medium | Atomic jobs and reconciliation |
| R12 | Student PCs run inconsistent dependencies | Medium | High | Locked environment manifest |

Review at every milestone; risks remain open until supported by actual test evidence.
