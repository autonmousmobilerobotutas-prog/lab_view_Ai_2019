# Open decisions, unknowns and blockers

| ID | Question | Why it matters | Default |
|---|---|---|---|
| O-01 | Exact LabVIEW 2019 edition/bitness/patch? | Scripting and myRIO compatibility | Block native build |
| O-02 | Windows version and CPU/RAM/GPU? | NI and local LLM support | Model unselected |
| O-03 | Does BuilderProbe VI succeed? | Native generation feasibility | M0 incomplete |
| O-04 | Which toolkit and Studica VIs are installed locally? | Node registry mapping | Host-only |
| O-05 | Exact motors, controllers and channel assignments? | Four-motor control | No hardware build |
| O-06 | Exact compatible robot .lvproj and subVI connector signatures? | Target and types | Unverified |
| O-07 | Which local Ollama model meets speed/quality targets? | AI capability | Benchmark |
| O-08 | What code distribution license will team choose? | Third-party obligations | Private repo |
| O-09 | Are external reference sources redistributable? | Data compliance | Link only |
| O-10 | How is emergency stop physically implemented? | Safety | No physical execution |

Design defaults already fixed: local-first, minimal host demonstration, versioned IR, no arbitrary command generation, source copies only, build-only robot control.
