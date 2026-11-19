# Milestone 1 handoff — usable Windows desktop app

## Release status

Milestone 1 is complete on branch `codex/robot-full-stack`. The deliverable is
a local-first PySide6 desktop companion with persistent session history,
approval-safe plan review, robot catalog questions and an honest mock-only build
path. It does not claim native LabVIEW VI generation.

PR: https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/18

## Implemented

- Added the dark engineering workspace with Assistant, Components, Layout and
  History sections, target/status controls, plan inspector and build evidence.
- Connected SQLite `SessionStore` to the UI. Conversations restore as inert
  transcript data; approval is never persisted or restored.
- Invalidated stale approval when prompts or targets change, when replanning
  starts, and when a replacement plan fails. Async plan results are revision
  checked and the target is rechecked before build.
- Fixed `robot --catalog <file> ask` so answers use the selected catalog.
- Added a reproducible PyInstaller one-folder build and isolated native DLL
  discovery from host-tool `PATH` contamination.

## Evidence recorded on Windows 10 / Python 3.12.16

- `pytest -q`: 292 passed, 5 skipped. The skips require Windows symlink
  privilege and are not evidence that those symlink cases passed.
- `ruff check .`: passed.
- `compileall -q src`: passed.
- `scripts/doctor.py`: passed; native LabVIEW M0 was not checked.
- Packaged `RobotEngineeringAssistant.exe --smoke`, launched from
  `C:\Windows\Temp`: exit code 0.
- A copied release outside the checkout: exit code 0 and normal desktop launch
  confirmed with the expected tabs, plan controls, target tree and honest
  offline/native-unverified status.
- Bundle audit: no `.vi`, `.lvproj`, `.lvlib`, `.lvclass`, `.lvbitx`, NI DLL,
  private key, token or user project data. `certifi\cacert.pem` is the expected
  public CA bundle used by HTTPX.

## Deliverable and rebuild

Verified folder:
`C:\Users\Akram\Documents\Codex\2026-11-18\of-x20\outputs\RobotEngineeringAssistant-M1-Verified`

Rebuild with `python scripts/build_windows.py`; keep the EXE and `_internal`
folder together.

## Honest blockers / next milestone

- Complete Qt/PySide6 LGPL notice and relinking-material review before external
  distribution, then test on a clean Windows account or VM.
- Native LabVIEW 2019 VI generation remains blocked on licensed-machine M0
  scripting evidence and a reviewed builder implementation.
- Next product milestone: grounded K01–K16 engineering knowledge, measured
  mechanical/electrical checks, bridge history/cancellation hardening and CI.
- Do not auto-deploy to hardware or treat software cancellation as an E-stop.
