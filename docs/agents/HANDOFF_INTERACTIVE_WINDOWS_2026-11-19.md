# Interactive Windows application handoff

The internal Windows bundle is ready on the build workstation. Open
`RobotEngineeringAssistant.exe` in the following directory and keep
`_internal` alongside it.

```text
C:\Users\Akram\Documents\Codex\2026-11-18\of-x20\outputs\RobotEngineeringAssistant-Interactive-Verified
```

Use **Overview** for subsystem status and recent conversations. In
**Components**, search **MXP-MD2** to open the details, compare components,
ask a question, or explore the pinout. Use **View 3D model** to import an
approved local STEP, STL, or triangulated OBJ. The bundle includes the STEP
converter. The authorized Studica 62534 candidate file was supplied
separately for testing.

## Published phases

- Grounded knowledge and review fixes, 347 passed and 5 skipped. [PR #23](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/23), `41bace7`.
- Component workspace and history, 353 passed and 5 skipped. [PR #24](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/24), `61c6994`.
- Read-only pinout and allocation review, 358 passed and 5 skipped. [PR #25](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/25), `3293b08`.
- Local CAD explorer, 362 passed and 5 skipped. [PR #26](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/26), `6a41bfc`.

## Integrated verification

- Release branch `feat/interactive-windows-release` is stacked on PR #26.
- Full suite returned **363 passed, 5 skipped** on Windows 10 with Python
  3.12.16. The skips require Windows symlink privilege. Ruff, compileall,
  doctor, and the diff check passed.
- The intermittent session-ordering issue was reproduced with a fixed clock
  and corrected. SQLite writes now preserve recency ordering during clock ties.
- The copied executable passed the native Qt workspace check with a working
  directory outside the repository. Inspected captures at 1280×720,
  1440×900, and 1920×1080. The check exercised MD2 lookup and pinout,
  offline chat and history restore, and import of the actual 62534 STEP.
- The 311-file bundle audit found no matches for CAD, LabVIEW project files,
  NI DLLs, PDF manuals, data stores, or credential filename patterns.
- Executable SHA-256:
  `12A428F142C076E300E86731CFE942AD82015A46E371C51B852B204AB0399AE4`.
- Screenshots and the verification result are in the adjacent
  `RobotEngineeringAssistant-Interactive-Verified-Screens` directory.

## Continue on another Windows machine

Check out `feat/interactive-windows-release` from GitHub and follow
[Windows packaging](../../packaging/windows.md). For source builds with STEP,
install `.[ui,dev,cad]` and PyInstaller, then run
`python scripts/build_windows.py --with-step`.

The app uses curated offline claims and opens approved reference links.
In-app ingestion of local manuals or authenticated Drive and web documents,
approved imagery for most parts, and a measured robot assembly remain pending.
MD2 physical revision, wiring, and hardware results remain unverified. External
installer distribution requires Qt/PySide6 and Open Cascade license review
and clean-machine validation.
