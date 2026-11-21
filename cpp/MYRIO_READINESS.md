# NI myRIO-1900 C++ target readiness

**BLOCKED.** The project has historical evidence of a myRIO-1900 connection
and a Linux ARMv7 kernel with NI 7.0 in its release string. The exact target
package and runtime versions are still needed to match a toolchain. This
milestone used no controller access. The Windows and WSL2 builds are laptop
simulation builds. A future Linux arm64 Raspberry Pi 5 build would be a separate
target from the 32-bit NI Linux Real-Time system.

## Official guidance and scope

- The myRIO-1900 is a Zynq-based device. Use the 32-bit NI Linux Real-Time ARM
  cross toolchain and its matching sysroot. NI describes the Cortex-A9 sysroot
  and ARM VFPv3/softfp flags. NI's GCC matrix lists GCC 6.3.0 for the 2018–2019
  ARM toolchain and a newer ARM toolchain for 2026 Q3. The newer compiler is
  a candidate only after checking runtime compatibility. The 2018–2019
  toolchain must prove support for the C++17 library headers used here.
  [myRIO-1900 specifications](https://docs-be.ni.com/bundle/myrio-1900-getting-started/raw/resource/enus/376047d.pdf),
  [NI toolchain releases](https://nilrt-docs.ni.com/cross_compile/config_dev_system.html),
  [NI ARM CMake flags](https://nilrt-docs.ni.com/cross_compile/config_vs_code.html).
- NI's archived myRIO guide describes C/C++ on the processor with the
  shipping FPGA personality and the separate C Support for myRIO package.
  Use the exact driver, support package and matching personality API
  confirmed for the installed target. LabVIEW 2019 editor detection does
  not establish any of those versions. FPGA Interface C API assets, when
  needed, include the generic API and a bitfile-specific generated header and
  signature. This work uses no NI headers, bitfiles, or register definitions.
  [NI myRIO C and C++ guide](https://knowledge.ni.com/KnowledgeArticleDetails?id=kA03q000000x0daCAA&l=en-US),
  [C Support for myRIO](https://www.ni.com/en/support/downloads/software-products/download.c-support-for-myrio.html),
  [FPGA Interface C API](https://www.ni.com/en/support/documentation/supplemental/09/introduction-to-the-fpga-interface-c-api.html).
- A software stop in the simulator is independent from a physical
  emergency-stop circuit. Future live integration requires a separately
  reviewed and tested physical stop system and supervised hardware work.

## Local dependency checks

```text
python scripts/check_myrio_cpp.py
python scripts/check_myrio_cpp.py --compiler <NI-C++-path> --sysroot <NI-sysroot>
```

The script searches PATH and the optional `--sdk-root`, reports version,
triple and sysroot, and preprocesses standard headers with NI ARM flags when
a candidate is present. It checks for the named libstdc++, libgcc and glibc
libraries and accepts optional local `--fpga-header` and `--personality-header`
paths for future I/O work. It reports BLOCKED (exit code 2) until a separate
comparison against verified target package versions is available. It produces
no target binaries or device changes.

For Milestone 7E, first match the SDK against the installed NI Linux Real-Time
OS, glibc, libstdc++, loader ABI, NI-RIO and C Support versions. Then perform
an offline ARMv7 build of the portable core and inspect the resulting ELF
machine, EABI/float attributes, dynamic interpreter, needed libraries and
versioned runtime symbols against the matching sysroot and recorded target
inventory. Review the exact default FPGA personality and I/O requirements
separately before enabling any future adapter. Cross-compiling successfully
would establish a build result, with execution and physical tests still
pending.
