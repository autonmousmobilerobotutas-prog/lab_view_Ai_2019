# Milestone 3A handoff — local engineering datasheets

Branch `feat/milestone-3a-local-datasheets` is stacked on PR #27,
`feat/interactive-windows-release` at `c9f0aa6`.

## Try it

From the source checkout, update the virtual environment with
`python -m pip install -e ".[ui,dev]"` (or the equivalent `uv pip install`
command), then run `python -m labview_ai.ui`. Open **Research & Sources**
and import an approved local PDF. Enter model, revision and publisher from
the document when known. Link it to a kit component to find it later through
**Components → Local datasheets**, including after navigating back from CAD.

Search by technical terms, title or short source ID. The panel shows matching
pages, highlights query words, and previews the original page as an image.
Use **Explain this section** on the selected page or **Answer from matching
sources** to compare evidence. In chat, use **Ask robot** with
`Research: myRIO-1900 rev 376047C power supply voltage range` after importing
that manual and entering its model and revision.

## Storage and evidence

- The app keeps original PDF bytes, SHA-256, import date, title and author,
  component mapping, publisher/model/revision and page text in a private
  SQLite/FTS5 database at `research/sources.sqlite3` under the app data
  directory. It records a basename instead of an original absolute path.
- Import runs on the existing worker pool. Supported input is a local,
  unencrypted PDF up to 20 MiB, 300 pages and two million extracted characters.
  Deleting a source removes the local copy and index entries while leaving
  the user's original file and backups intact.
- Source identifiers and one-based PDF page numbers accompany each retrieved
  claim. Answers report quoted evidence or clearly labeled specification
  rows. Disagreement checks compare like labels and units within a model
  and revision. User-entered publisher and identity metadata do not verify
  the source or the installed board.
- Existing curated claims, approval controls, pinout and CAD data retain
  their separate trust boundaries. PDF answers and prompts are not written
  into persistent session history. PDF actions and attachments are not
  invoked by parsing or raster preview.
- Scanned pages are visually inspectable and unsearchable without a text
  layer. Table and diagram interpretation, OCR, deep semantic matching,
  and automatic publisher authentication remain outside this slice.

## Verification

- Final full pytest: **371 passed, 5 skipped** in 12.99 seconds. The skips
  require Windows symlink privileges. Ruff, compileall, doctor and the diff
  check passed.
- An earlier suite run hit a Windows native preview crash. The preview now
  closes the PDF renderer before showing a modeless image. The complete UI
  suite passed with 75 tests before the final full rerun.

- Imported the official NI myRIO-1900 guide 376047C in a temporary private
  database. Extracted 32 of 32 text pages. The scoped supply-voltage query
  cited PDF page 24 and omitted unrelated output-rail figures.
- Tests cover persistence, offline retrieval, page and revision scope, input
  errors, listed conflicts, document instructions, deletion, and Qt preview
  and chat boundaries.
- The existing packaged Windows executable was retained. This milestone was
  verified from source on Windows 10 and Python 3.12.16.

## Milestone 3B checklist

- Add a permissioned Drive picker using supported OAuth and APIs, scoped to
  explicitly selected files or folders. Preserve source IDs, timestamps and
  access state. Treat synchronization as an explicit user action.
- Add opt-in public manufacturer research. Show original URLs, publication and
  retrieval dates, exact product revisions and online versus cached status.
- Reuse the local index and evidence boundary. Preserve conflicting versions,
  keep private caches and credentials out of Git, and test offline fallback
  and revoked or unavailable credentials. No remote integration was added in 3A.
