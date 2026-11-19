# Packaging and distribution notes

This folder documents how to run and package the **Python/Qt desktop
companion** on Linux (Omarchy) and Windows. It ships no NI/Studica binaries, no
model weights, no `.vi`/`.lvproj` files and no secrets — those are excluded by
the repository `.gitignore` and by project hard rule 4.

| File | Audience |
| --- | --- |
| [linux.md](linux.md) | Omarchy/Arch development and mock/planning-mode runs |
| [windows.md](windows.md) | Windows workstation packaging **plus** the separately-installed real NI/LabVIEW prerequisites |

## Ground rules for every package

1. **The UI package must start without NI software.** `labview_ai.ui` imports
   no Windows/COM/NI modules; this is enforced by
   `tests/ui/test_no_windows_imports.py`.
2. **Real NI runtime is installed separately by the user** on Windows. We do
   not redistribute LabVIEW, NI runtime engines, myRIO drivers, Studica
   libraries or any licensed content.
3. **PySide6 is LGPL.** Any frozen bundle must either link PySide6/Qt as
   dynamically loaded libraries or include the corresponding LGPL texts and
   relinking materials. Review the license obligations before distributing a
   binary.
4. **No silent downloads at runtime.** The app talks only to loopback Ollama
   (`127.0.0.1:11434`) when the user allows a status refresh.
5. **Status honesty is part of packaging:** a Linux or unproven-Windows build
   must still display `MOCK_ONLY` / `UNVERIFIED` correctly. Verify with:

~~~bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m labview_ai.ui --smoke
.venv/bin/python -m pytest -q
~~~

## Validation status

- The Windows PyInstaller one-folder companion build was executed and verified
  outside the source checkout on 2026-11-19; see `windows.md` for the command,
  checks and remaining distribution-license item.
- Native VI generation is still unverified and requires LabVIEW 2019 M0
  evidence. A working desktop package is not evidence of native VI generation.
