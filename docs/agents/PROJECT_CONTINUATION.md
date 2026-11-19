# Project continuation

## Verified checkpoint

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

## Scope and next step

Public research currently supports direct PDF retrieval and a curated
reference entry. General web search and HTML indexing remain outside this
slice. Cached reference metadata does not establish installed hardware
identity, electrical compatibility, or physical tests.

The next development target is **Milestone 3C**. First sign in with the
team's Desktop OAuth client, import one approved Drive PDF and one approved
Google Doc, then verify citation, sync, revocation and offline reopening.
Next review redistribution obligations, build a versioned Windows package,
and repeat those checks on a clean supported Windows machine before
publishing installer or release assets. This checkpoint ships source code.
The previous Windows executable was retained.
