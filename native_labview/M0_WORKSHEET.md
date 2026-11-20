# M0 BuilderProbe worksheet (fill on the Windows machine)

Keep this worksheet in the private evidence folder, not in the public Git tree.
Write only what you actually observe. Empty/unknown means the M0 gate is not
passed. Do not paste license keys, serial numbers or tokens.

## A. Environment

| Field | Observed value | Screenshot file |
| --- | --- | --- |
| Date/time | | |
| Windows edition/build | | |
| LabVIEW full version (`Help → About LabVIEW`) | | |
| NI License Manager development-system status | | |
| Bitness (32/64) | | |
| myRIO Toolkit 2019 installed? | | |
| VI Scripting option available? | | |
| Exact Tools → Options → VI Server labels | | |
| Manually created host Add VI saved, reopened and run? | | |

## B. Scripting discovery

For each operation record the exact palette/Quick Drop name, selected class,
property/method terminal names and types. Do not guess; copy what LabVIEW shows.

| Purpose | Exact name observed | Class/menu path | Inputs | Outputs/error behaviour | Available? |
| --- | --- | --- | --- | --- | --- |
| Open application reference | | | | | |
| Create/open target VI | | | | | |
| Add DBL control A | | | | | |
| Add DBL control B | | | | | |
| Add DBL indicator Result | | | | | |
| Place native Add | | | | | |
| Resolve Add terminals | | | | | |
| Create three wires | | | | | |
| Save target VI | | | | | |
| Close references | | | | | |
| Reopen target VI | | | | | |

Record any class cast used, any missing property/method and the exact error code.

## C. Generated VI inspection

| Check | Observed | Screenshot/log |
| --- | --- | --- |
| Generated from `BuilderProbe.vi` (not Python) | | |
| Reopened from disk in LabVIEW | | |
| Run arrow not broken | | |
| Two DBL controls A/B present | | |
| DBL indicator Result present | | |
| Add primitive and three wires present | | |
| SHA-256 of generated VI (`Get-FileHash`) | | |
| SHA-256 of BuilderProbe.vi | | |

## D. Functional tests

| A | B | Expected Result | Observed Result | Pass? | Screenshot |
| --- | --- | --- | --- | --- | --- |
| 2 | 3 | 5 | | | |
| -1 | 0 | -1 | | | |

## E. Failures and stop decision

| Time | Operation | Exact error/dialog | Decision (continue/stop/blocked) |
| --- | --- | --- | --- |
| | | | |

Stop and mark M0 blocked if VI Scripting is unavailable, a required operation is
missing, the Run arrow is broken, the numeric results are wrong, or the output
VI cannot be reopened.

## F. Review sign-off

- Reviewer:
- Date:
- Statement: "I observed the above on the intended Windows LabVIEW 2019
  installation. The generated VI was reopened and functionally tested. No
  artifact was fabricated by Python."
- Evidence folder path (outside Git):
- `m0_passed` set to true only after A–F are complete: yes / no

**Current status: BLOCKED.** The installed NI scratch example created a new
array-arithmetic VI. The scalar Add VI, its saved-file reopen, and both
arithmetic cases are pending.
