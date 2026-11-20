# Windows LabVIEW 2019 M0 BuilderProbe — manual proof package

**M0 STATUS: BLOCKED.** NI License Manager reports the LabVIEW 2019 development
system as licensed. NI's installed scratch example scripted a new array-arithmetic
VI. M0 still requires a saved scalar Add VI, a fresh reopen, and both functional tests.
See the [project continuation](../docs/agents/PROJECT_CONTINUATION.md) for
the observed environment and the next checkpoint.

This document is the operator procedure for the required M0 experiment. It
records the exact GUI actions to perform, what to capture, and what counts as
evidence. Do not edit the procedure to claim success without performing it.

## 0. What M0 must prove

On the **same Windows machine and exact LabVIEW 2019 installation** intended for
the project:

1. VI Scripting functions, properties and methods are available and licensed.
2. A manually built `BuilderProbe.vi` can create a blank VI, add two DBL
   controls (`A`, `B`), add a DBL indicator (`Result`), add a native Add primitive,
   resolve its terminals and create the three required wires.
3. The generated `Add_Two_Numbers.vi` is saved, all VI Server references are
   closed, and the VI is reopened from disk.
4. The reopened VI has a working Run arrow and yields `2 + 3 = 5` and
   `-1 + 0 = -1`.
5. The exact class/property/method/terminal names and any failures are recorded.

A file with a `.vi` extension, a JSON schematic or a Python mock report is **not**
evidence. Only a real, reopened, functionally tested LabVIEW VI counts.

## 1. Preconditions and stop conditions

Record these before touching the probe:

- Windows edition/build, CPU, RAM, local username (no serial numbers or license keys).
- LabVIEW **Help → About LabVIEW**: full version string (for example `19.0f2`)
  and **32-bit or 64-bit**. Take a screenshot.
- NI myRIO Toolkit 2019 / Real-Time components: installed or not. NI's myRIO
  toolkit requires 32-bit LabVIEW; do not mix bitness silently.
- **Tools → Options → VI Server**: record whether VI Scripting functions,
  properties and/or methods checkboxes exist and are enabled. Take a screenshot
  of the exact labels you see. If the section or required checkboxes are absent,
  **STOP** and mark M0 blocked.
- Confirm a new local VI can be created, saved and run without a missing-license
  or activation prompt.

**Stop and escalate if:** VI Scripting is unavailable; a required palette
function is missing; the probe cannot save/reopen the target; the Run arrow is
broken; numeric results are wrong; the installed LabVIEW is not the intended
2019 installation; or the myRIO Toolkit bitness conflicts with LabVIEW.

## 2. Evidence folder (outside the public repository)

Create a private folder outside the Git tree, for example:

```text
C:\Users\<you>\labview-ai-evidence\M0-2026-11-16\
```

Never commit the following to Git:

- `BuilderProbe.vi`, `Add_Two_Numbers.vi`, any `.lvproj`, `.lvlib`, `.lvclass`
- screenshots containing usernames, machine names, license/serial data
- full LabVIEW logs that may contain private paths or NI licensing details

The reviewable evidence JSON can stay in that folder. Only the filled hashes,
version strings and test outcomes should be quoted in the PR narrative.

PowerShell hashes (run in the evidence folder):

```powershell
Get-FileHash -Algorithm SHA256 .\BuilderProbe.vi
Get-FileHash -Algorithm SHA256 .\Add_Two_Numbers.vi
```

## 3. Stage A — environment evidence (GUI actions)

1. Open NI License Manager and verify **LabVIEW 2019 → Development System**
   reports **Licensed**. Launch LabVIEW 2019 from the intended installation.
2. Open **Help → About LabVIEW**. Screenshot the version and bitness.
3. Open **Tools → Options → VI Server**. Screenshot the VI Scripting section.
4. Record in the evidence JSON:
   - `labview.year: 2019`
   - exact `labview.version` string
   - `labview.bitness: 32` for this milestone
   - `labview.development_license_usable: true` after checking the license and
     saving and running a manually created host Add VI
   - `labview.vi_scripting_enabled: true` only if the required scripting
     options are actually enabled.

Do not set `m0_passed` yet.

The NI Community Add example has a **File Dialog** and starts the generated VI.
A synchronous ActiveX `Run` can keep waiting after the client times out, and
the already-started VI can keep running after the client exits. Use that sample
only with a visible local editor. For automation, use a BuilderProbe that accepts
the output path as an input, saves without dialogs, and returns without running
the generated VI. Verify it separately after reopening. The observed `0x408`
was on listing loaded VIs and did not prevent opening an explicit VI path.

## 4. Stage B — build BuilderProbe.vi manually in the LabVIEW editor

This stage is performed by a human in LabVIEW. Python must not generate or
modify this VI.

1. **File → New VI**. Save it as `BuilderProbe.vi` in the evidence folder.
2. Add front-panel inputs used by the probe, for example:
   - an output-folder path control,
   - a target VI-name string control,
   - a status string indicator and an error-cluster indicator if available.
3. Open the block diagram (**Window → Show Block Diagram**, `Ctrl+E`).
4. Use **Quick Drop** (`Ctrl+Space`) or the **Functions** palette to locate VI
   Server/application-control and VI-scripting functions. Search terms to try,
   recording exactly which are present:
   - `Open Application Reference`
   - `Open VI Reference`
   - `New VI`
   - `Property Node`
   - `Invoke Node`
   - `To More Specific Class`
   - `Close Reference`
   - `Simple Error Handler`
5. For every function/property/method used, record:
   - exact palette path or Quick Drop result name,
   - exact class selected in a Property/Invoke Node's class menu,
   - exact property or method name as shown in LabVIEW,
   - terminal names and any required input/output types,
   - whether LabVIEW required a class cast (`To More Specific Class`).
6. Build the probe so it performs this sequence:
   - create a new blank VI,
   - add two DBL controls named `A` and `B`,
   - add one DBL indicator named `Result`,
   - add the native **Programming → Numeric → Add** primitive,
   - resolve the Add inputs/output and create wires `A → x`, `B → y`,
     `Add result → Result`,
   - save the target as `Add_Two_Numbers.vi` under the evidence folder,
   - close every reference it opened,
   - reopen the saved target and report success or the native error.
7. Run `BuilderProbe.vi` (click **Run** or press `Ctrl+R`). If the Run arrow is
   broken, capture the exact error list; do not hand-edit the output into
   existence.
8. Record the exact observed errors, warning codes, dialogs and any property or
   method that was unavailable.

If a scripting operation is not available, record the failure and **stop**.
Do not substitute a placeholder VI or a Python-written binary.

## 5. Stage C — reopen and functionally test the generated VI

1. Close the generated VI and all references, then reopen
   `Add_Two_Numbers.vi` from disk in LabVIEW.
2. Confirm the Run arrow is not broken. Screenshot the block diagram.
3. On the front panel, enter `A = 2`, `B = 3`; run; record `Result = 5`.
   Screenshot the result.
4. Enter `A = -1`, `B = 0`; run; record `Result = -1`. Screenshot the result.
5. Record each case in `functional_tests` in the evidence JSON with numeric
   `expected`, numeric `observed` and `passed: true` only when observed equals
   expected.
6. Hash the generated VI with `Get-FileHash` and put the lowercase SHA-256 into
   `generated_vi_sha256`.

## 6. Stage D — complete and review the evidence JSON

Copy `M0_EVIDENCE_TEMPLATE.json`, fill it truthfully and store it outside Git.
Set `m0_passed: true` only when Stages A–C all pass and the hashes are recorded.
The native adapter rejects `m0_passed` false, a missing generated-VI hash, a
failed functional case, a non-2019 version or disabled VI Scripting.

Required fields consumed by `NativeDispatcherAdapter`:

```json
{
  "schema": "labview-ai-m0-evidence/v1",
  "m0_passed": true,
  "labview": {
    "year": 2019,
    "bitness": 32,
    "version": "19.0fX",
    "vi_scripting_enabled": true,
    "development_license_usable": true
  },
  "reopened_in_labview": true,
  "generated_vi_sha256": "<64 lowercase hex>",
  "functional_tests": [
    {"case": "2 + 3", "expected": 5, "observed": 5, "passed": true},
    {"case": "-1 + 0", "expected": -1, "observed": -1, "passed": true}
  ],
  "reviewer": "<name>",
  "recorded_at": "<ISO-8601 timestamp>"
}
```

Never set these fields from a mock run, a Python test or a fabricated file.

## 7. How the bridge uses the evidence

Only after the review:

```powershell
$env:LABVIEW_AI_M0_EVIDENCE = "C:\Users\<you>\labview-ai-evidence\M0-2026-11-16\m0_evidence.json"
$env:LABVIEW_AI_NATIVE_DISPATCHER = "C:\path\to\reviewed\dispatcher"
```

Even with valid evidence, **native is still blocked in bridge 0.1.0** because no
native runner has been implemented or reviewed. The adapter reports
`NATIVE_RUNNER_NOT_IMPLEMENTED`; that is intentional. Implementing the runner is
the next milestone and requires:

- a reviewed `Builder.vi`/dispatcher design,
- the exact M0 class/terminal names,
- an approved node allowlist (currently `numeric.add` and `boolean.and` are
  `candidate-unverified` with `native_verified: false`),
- successful readback and functional evidence for the host Add subset.

See `BUILDER_SUBSET_PLAN.md` for the only planned first native subset.

## 8. Evidence checklist for the PR

- [ ] About LabVIEW screenshot: version + bitness.
- [ ] VI Server / VI Scripting options screenshot.
- [ ] BuilderProbe front panel and block diagram screenshots.
- [ ] Exact class/property/method/terminal worksheet.
- [ ] Generated Add_Two_Numbers VI block diagram after reopen.
- [ ] Front panel screenshots for `2 + 3 = 5` and `-1 + 0 = -1`.
- [ ] SHA-256 of BuilderProbe and generated VI.
- [ ] Functional test JSON with numeric observations.
- [ ] Reviewer name/date and statement that the evidence is from the intended
      Windows LabVIEW 2019 installation.
- [ ] Confirmation that no NI/Studica binaries, `.vi` files, screenshots or
      license data were added to the public Git tree.

Until every item is present and reviewed, the honest status is
**M0 NOT PASSED / native builder blocked**.
