# Windows redistribution review

Status: **internal candidate only**. Wheel notice collection and on-disk
bundle inspection are compliance inputs. External redistribution still
requires approval of the exact artifact and fulfillment of the obligations.

| Material | Review result and required evidence |
| --- | --- |
| PySide6, Shiboken, Qt and Qt PDF | Upstream provides LGPL/GPL and commercial options. Select a valid license path for the exact binaries, supply notices and corresponding sources or a valid offer, preserve library replacement and reverse engineering for debugging, and verify the packaged replacement path. Qt PDF also needs the exact PDFium and other bundled third-party notices. The installed Python wheels expose commercial-reference texts, which alone do not establish compliance. [Qt obligations](https://www.qt.io/development/open-source-lgpl-obligations) · [Qt for Python licenses](https://doc.qt.io/qtforpython-6/licenses.html) · [Qt PDF licensing](https://doc.qt.io/qt-6/qtpdf-index.html) |
| CadQuery OCP wrapper and OCCT | The wrapper is Apache-2.0. OCCT and its transitive C/C++ libraries require separate review. Retain the exact OCCT license and exception, matching source and build correspondence, and supporting notices for the bundled Windows DLLs. Wheel metadata for the wrapper does not establish those obligations are met. [OCP sources](https://github.com/CadQuery/OCP) · [OCCT source and terms](https://github.com/Open-Cascade-SAS/OCCT) |
| PyInstaller, Python, native libraries and Python dependencies | Review the bootloader exception plus exact CPython runtime and Microsoft runtime terms. Match the archive contents to dependency notice files, including bundled cryptography/OpenSSL and certificate material. The generated notice inventory describes the build environment and does not substitute for the exact redistributed bill of materials. [PyInstaller license](https://pyinstaller.org/en/stable/license.html) · [PSF license](https://docs.python.org/3/license.html) |
| Application and data | The checkout has no top-level project license file. Obtain the owner's distribution terms for the app. The build excludes private source data, credentials, local databases, NI binaries, VI projects, and CAD files. Review the generated file manifest and frozen archive contents before promotion. |

## Promotion evidence required

1. Record exact package and bundled native-library origins, corresponding source
   versions and required notices, and approve the application's distribution terms.
2. Validate library replacement as required for the selected license path.
3. Repeat installation, offline research, CAD, and live Drive acceptance on
   a clean supported Windows device. Verify uninstall behavior for an
   installer that is governed by the approved terms.
4. Only then prepare a versioned installer, signature and release assets.
   CI uploads diagnostics and checksums only while this gate is open.
