# Robot Engineering Assistant for Windows

This Windows x64 portable release candidate contains the desktop app and its
runtime. Extract the entire ZIP to a writable folder and double-click
`RobotEngineeringAssistant.exe`. Keep `_internal` alongside it. The candidate
is unsigned and intended for internal verification. Verify the ZIP checksum
from your team before opening it.

- **Overview** shows subsystem evidence and saved conversations.
- **Components** opens the catalog, pinout, and 3D viewer. Import approved
  local STL, triangulated OBJ, or STEP files (STEP requires the STEP build).
- **Research & Sources** imports local PDFs and searches cached pages offline.
  For Drive, enable Drive API in your team's Google Cloud project, choose its
  Desktop OAuth client JSON locally, and authorize a test account in the
  browser. Use an approved PDF or Google Doc to verify import and citations.
  Use **Disconnect and revoke** to end the session. Approved cached sources
  remain available offline and can be removed from the library.
- **Settings** controls appearance and the optional local planner. On a
  first run with no model installed, offline planning and research are
  available. Native LabVIEW remains unverified and builds use `MOCK_ONLY`.

If Windows reports a missing dependency, re-extract the complete ZIP and check
that `_internal` is present. A shortcut may point at the extracted EXE. To
remove the portable app, close it and remove its shortcut and extracted
directory. Saved conversations and research remain in the Windows
per-user application data directory unless removed separately.

The local diagnostics mode runs in a temporary profile and saves a result:

```powershell
Start-Process .\RobotEngineeringAssistant.exe -Wait -PassThru -ArgumentList '--verify-workspace', 'C:\Temp\RobotVerify', '--verify-step'
```

Leave out `--verify-step` for a bundle without Open Cascade. Use
`--verify-cad` with an approved local model for a separate geometry check.
