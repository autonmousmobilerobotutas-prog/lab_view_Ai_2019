"""Inspect a local NI Linux Real-Time SDK without compiling, installing, or contacting a target."""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

NI_COMPILERS = ("arm-nilrt-linux-gnueabi-g++", "arm-nilrt-linux-g++")
ARM_FLAGS = ("-march=armv7-a", "-mfpu=vfpv3", "-mfloat-abi=softfp")


def probe(compiler, *args, source=""):
    try:
        result = subprocess.run(
            [str(compiler), *args],
            input=source,
            text=True,
            errors="replace",
            capture_output=True,
            timeout=8,
            check=True,
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def compiler_in(root):
    for name in NI_COMPILERS:
        if found := shutil.which(name):
            return Path(found)
    if root and root.is_dir():
        for name in NI_COMPILERS:
            for variant in (name, name + ".exe"):
                if found := next(root.glob(f"*/**/usr/bin/*/{variant}"), None):
                    return found
    return None


def inspect(compiler, sysroot, sdk_root, fpga_header, personality_header):
    compiler = compiler or compiler_in(sdk_root)
    report = {
        "status": "BLOCKED",
        "target_runtime": "NI Linux Real-Time 7.0 (historical project evidence)",
        "runtime_compatibility": "unverified against installed target package versions",
        "compiler": str(compiler) if compiler else None,
        "compiler_version": None,
        "target_triple": None,
        "architecture": None,
        "abi": None,
        "sysroot": str(sysroot) if sysroot else None,
        "headers": {},
        "libraries": {},
        "missing": [],
    }
    missing = report["missing"]
    if compiler:
        report["compiler_version"] = next(iter(probe(compiler, "--version").splitlines()), None)
        report["target_triple"] = probe(compiler, "-dumpmachine") or None
        if sysroot is None and (reported := probe(compiler, "-print-sysroot")):
            sysroot = Path(reported)
            report["sysroot"] = reported
    if not report["compiler_version"]:
        missing.append("Runnable NI GNU ARMv7 C++ compiler")
    if not re.fullmatch(r"arm[^-]*-nilrt-linux(?:-gnueabi)?", report["target_triple"] or ""):
        missing.append("NI 32-bit ARM Linux target triple")
    if not sysroot or not sysroot.is_dir():
        missing.append("Matching Cortex-A9 NI SDK sysroot")
    if (
        compiler
        and sysroot
        and sysroot.is_dir()
        and "NI 32-bit ARM Linux target triple" not in missing
    ):
        flags = (f"--sysroot={sysroot.resolve()}", *ARM_FLAGS)
        macros_text = probe(
            compiler,
            *flags,
            "-std=c++1z",
            "-dM",
            "-E",
            "-x",
            "c++",
            "-",
            source="#include <features.h>\n#include <cmath>\n#include <optional>\n#include <string_view>\n",
        )
        macros = dict(re.findall(r"^#define (\w+) ([^\n]+)$", macros_text, re.MULTILINE))
        report["architecture"] = macros.get("__ARM_ARCH")
        report["abi"] = (
            "ARM EABI hard float"
            if "__ARM_PCS_VFP" in macros
            else "ARM EABI softfp (NI flags)"
            if "__ARM_EABI__" in macros
            else None
        )
        report["cxx_language"] = macros.get("__cplusplus")
        report["libstdcxx_headers"] = macros.get("__GLIBCXX__")
        report["glibc_headers"] = [macros.get("__GLIBC__"), macros.get("__GLIBC_MINOR__")]
        report["headers"]["C++17 preprocessing"] = bool(macros)
        if report["architecture"] != "7" or report["abi"] != "ARM EABI softfp (NI flags)":
            missing.append("ARMv7 EABI softfp preprocessor evidence")
        if (
            not re.fullmatch(r"(?:2017|20[2-9][0-9])[0-9]{2}L", macros.get("__cplusplus", ""))
            or not macros.get("__GLIBCXX__")
            or not macros.get("__GLIBC__")
        ):
            missing.append("C++17, libstdc++ and glibc headers with NI ARM flags")
        for name in ("libstdc++.so", "libgcc_s.so.1", "libc.so.6"):
            located = probe(compiler, *flags, f"-print-file-name={name}")
            path = Path(located)
            detected = path.is_absolute() and path.is_file()
            report["libraries"][name] = str(path) if detected else None
            if not detected:
                missing.append(name)
    for name, path in (
        ("NiFpga.h", fpga_header),
        ("matching personality header", personality_header),
    ):
        report["headers"][name] = str(path) if path and path.is_file() else None
        if not report["headers"][name]:
            missing.append(name + " for future I/O adapter")
    missing.append(
        "Verify target glibc, libstdc++, NI-RIO and C Support versions against SDK and ABI"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--sysroot", type=Path)
    parser.add_argument(
        "--sdk-root", type=Path, default=Path("C:/build") if Path("C:/build").is_dir() else None
    )
    parser.add_argument("--fpga-header", type=Path)
    parser.add_argument("--personality-header", type=Path)
    options = parser.parse_args()
    print(json.dumps(inspect(**vars(options)), indent=2))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
