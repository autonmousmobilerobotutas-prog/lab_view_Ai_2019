# Project continuation

## Current checkpoint — Milestone 3C Windows release candidate

- Branch `feat/milestone-3c-windows-release`, built from implementation commit
  `f28d373187be56e6167a9ad92a442025a0b3a177`. Published parent is
  [PR #29](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/29)
  at `4454f13`.
- Windows x64 internal portable candidate `0.2.0rc1`, with PE version/icon,
  one-folder EXE, STEP backend, first-run instructions, wheel notices,
  and a hashed bundle manifest. The build environment is pinned to CPython
  3.12.16 and `packaging/windows-release-requirements.txt`.
- Final full suite on Windows 10 Home build 19045: **387 passed, 5 existing
  symlink-permission skips** in 13.85 seconds. Ruff, compileall, doctor and
  diff check passed.
- Extracted the final ZIP outside the repository. Verified 385 manifest
  hashes, Windows version metadata, and a native Qt smoke run with a
  temporary application profile and the development Python environment
  removed from the launch path. Verified component and MD2 pinout lookup,
  chat/history, offline PDF reopen/citation and page rendering, OAuth
  library loading, STL/OBJ/STEP, and the separately supplied approved 62534
  STEP. The normal disconnected Drive state was exercised.
- ZIP SHA-256: `A22882E7F5A3604A3CFA6A63C28F39A3C22A28458F01CB6D927CCE4EE836440D`.
- EXE SHA-256: `E0D658ED4E57DC67C0488EBE077E804E4A6D5C79AEB1DF6DBF3D1E0C7C94679E`.
- Local archive, extracted app and evidence:
  `C:\Users\Akram\Documents\Codex\2026-11-18\of-x20\outputs\RobotEngineeringAssistant-0.2.0rc1-win-amd64-Verified`.
- GitHub Actions workflow defines a Windows 2025 build and frozen smoke
  job. It uploads diagnostics only. This checkpoint records local
  results, not a hosted CI pass.

### Production promotion blockers and next exact step

1. No team Desktop OAuth client JSON or authorized test account was provided
   for this run. Use the team's Desktop OAuth setup to sign in, import one
   approved Drive PDF and one Google Doc, confirm page citations, sync, revoke
   access, and reopen both cached sources offline.
2. The available computer is Windows 10 Home. There is no accessible clean
   Windows machine or VM in this session. Repeat the portable checks on a
   clean supported Windows x64 machine with a standard user profile.
3. Complete the [redistribution review](../../packaging/REDISTRIBUTION_REVIEW.md).
   The exact notices, corresponding sources and library replacement check
   remain open, as do first-party distribution terms. After these checks,
   prepare and test the installer and publish signed release assets. The
   local archive is an internal candidate.

Milestone 4, the read-only NI myRIO connection center, is the next
development milestone after the 3C promotion gate.

## Previous checkpoint — Milestone 3B

- Milestone 3B source implementation: `b35c64a39b85e7b24d5be8c9ffcbb1dc2655c84b`
  on `feat/milestone-3b-remote-research`.
- Parent: [PR #28](https://github.com/autonmousmobilerobotutas-prog/lab_view_Ai_2019/pull/28)
  at `9c27818`, through PRs #27, #26, #25, #24 and #23.
- Full Windows suite: **378 passed, 5 skipped** in 13.59 seconds.
  The five existing skips require Windows symlink permissions. Ruff,
  compileall, doctor and the diff check passed.
- Live public test: retrieved and indexed the official NI 376047C PDF
  through the app's publisher transport. All 32 pages indexed. The
  supply-range answer cited PDF page 24 and the publisher URL.
- Drive tests used controlled HTTP and OAuth responses. They exercised
  desktop client configuration and PKCE, folder listing, refresh on 401,
  denied downloads, export, synchronization, revocation and offline cache.
  A real Google user consent and private Drive import were **not tested**.

## Use from source

Update the environment with `python -m pip install -e ".[ui,dev]"` or the
equivalent `uv pip install` command, then run `python -m labview_ai.ui`.

- **Research & Sources → Public sources** retrieves the selected official PDF
  and links it to the selected component, if supplied. Use the built-in
  myRIO guide or paste a direct HTTPS PDF URL on an approved publisher host.
  The cache records the final URL, publisher, fetch time, and any reported
  modification and content-version headers. A hardware revision must come
  from the applied document or user input.
- **Research & Sources → Google Drive** requires the team's own Google Cloud
  OAuth **Desktop app** client JSON with Drive API enabled. Configure the
  consent screen and add authorized testers as needed. Select the JSON
  locally and finish Google consent in the system browser. Follow the
  [Google desktop OAuth setup](https://developers.google.com/identity/protocols/oauth2/native-app).
- Drive authorization requests `drive.readonly` so the user can browse and
  search authorized files. Google policy or Workspace administrators may
  restrict this scope. Only explicit file selections are imported. Folder
  selection browses its contents. Direct PDFs download as PDFs, and Google
  Docs, Sheets and Slides export through the Drive API as PDFs.
- Select a cached Drive source and click **Sync selected Drive source** to
  update its indexed content. A changed provider version clears the prior
  document revision label pending review. Failed sync leaves the old copy.
- **Disconnect and revoke** drops session credentials even if Google is
  unreachable. If remote revocation cannot be confirmed, remove the grant
  through Google Account settings. Tokens are held in memory, so the app
  asks for consent again after restart. The chosen OAuth JSON and approved
  offline copies remain where they were stored. Remove cached copies with
  **Remove source**. Drive file ACLs are never modified.

## Milestone 3B scope

Public research currently supports direct PDF retrieval and a curated
reference entry. General web search and HTML indexing remain outside this
slice. Cached reference metadata does not establish installed hardware
identity, electrical compatibility, or physical tests.
