# Acceptance, PR and handoff checklist

Each agent's PR description **must contain**:

## Evidence
1. Goal and exact requirement IDs covered.
2. Changed files and confirmation all are in assigned ownership.
3. Commands executed and actual outputs (pass, fail, or skipped with reason).
4. Unit tests added and meaningful edge cases.
5. Windows-only behavior: not tested on Omarchy; no false claims.
6. No proprietary NI/Studica binaries, secrets, cached models or .venv added.
7. All user input, AI text and retrieved files treated as untrusted.
8. Compatibility with shared contracts confirmed.
9. Known limitations and follow-on issues.
10. Review needed by another team member; no self-merges.

## Local quality commands
Run inside the agent's worktree and own .venv:

~~~bash
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
.venv/bin/python -m compileall -q src
.venv/bin/python scripts/doctor.py
~~~

Agent UI may need QT_QPA_PLATFORM=offscreen for headless UI tests on Linux. A green mock test does not validate actual LabVIEW generation.

## Release gate sequence
- M0: Windows LabVIEW 2019 native VI Scripting probe passes and evidence saved.
- M1: Python-to-LabVIEW validated Add VI, no missing dependencies, deterministic tests.
- M2: Local Ollama prompts produce valid specs, offline; unknown nodes blocked.
- M3: UI runs without NI dependencies, detects unavailable native builder truthfully.
- M4: Verified motor template dependencies and supervised hardware plan.
- M5: Copy-based editing and audit logs.

## Lead's final integration review
Check: package imports across three subsystems; offline tests on Linux and Windows; exact spec shape; UI does not block; M0 evidence; no automatic motor actuation; immutable originals; clear mock-vs-real status.