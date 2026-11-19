"""Build the Windows one-folder app from a controlled dependency environment."""

import argparse
import importlib.util
import os
import platform
import subprocess
import sys
import tomllib
from importlib.metadata import version
from pathlib import Path

from windows_release import (
    archive_bundle,
    audit_bundle,
    collect_notices,
    icon_bytes,
    pe_version_resource,
    write_manifest,
)

ROOT = Path(__file__).resolve().parents[1]


def _build_environment() -> dict[str, str]:
    """Keep unrelated host tools from leaking native DLLs into the bundle."""
    environment = os.environ.copy()
    windows = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    environment["PATH"] = os.pathsep.join(
        (
            str(Path(sys.executable).resolve().parent),
            str(windows / "System32"),
            str(windows),
            str(windows / "System32" / "Wbem"),
        )
    )
    return environment


def main():
    if sys.platform != "win32":
        raise SystemExit("Build the Windows executable on Windows.")
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--with-step", action="store_true", help="bundle the optional OCP converter"
    )
    parser.add_argument(
        "--release-candidate", action="store_true", help="create a versioned internal ZIP"
    )
    args = parser.parse_args()
    app_version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    if version("labview-ai-copilot-2019") != app_version:
        raise SystemExit(
            "Install the current checkout into the build environment before packaging."
        )
    if platform.machine().casefold() not in {"amd64", "x86_64"} or sys.maxsize <= 2**32:
        raise SystemExit("This recipe requires 64-bit x86 Windows Python.")
    stem = f"RobotEngineeringAssistant-{app_version}-win-amd64"
    output_root = ROOT / "dist" / (stem if args.release_candidate else "windows")
    assets = ROOT / "build" / "release-resources"
    assets.mkdir(parents=True, exist_ok=True)
    icon = assets / "RobotEngineeringAssistant.ico"
    icon.write_bytes(icon_bytes())
    version_file = assets / "version.txt"
    version_file.write_text(pe_version_resource(app_version), encoding="utf-8")
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        "RobotEngineeringAssistant",
        "--icon",
        str(icon),
        "--version-file",
        str(version_file),
        "--paths",
        str(ROOT / "src"),
        "--collect-submodules",
        "labview_ai",
        "--collect-data",
        "labview_ai",
        "--collect-data",
        "jsonschema_specifications",
        "--copy-metadata",
        "labview-ai-copilot-2019",
        "--distpath",
        str(output_root),
        "--workpath",
        str(ROOT / "build/windows"),
        "--specpath",
        str(ROOT / "build"),
    ]
    if args.with_step:
        spec = importlib.util.find_spec("OCP")
        if spec is None or not spec.origin:
            raise SystemExit("Install the project's 'cad' extra before building with STEP support.")
        libraries = Path(spec.origin).parent.parent / "cadquery_ocp_novtk.libs"
        if not libraries.is_dir():
            raise SystemExit("Expected the Windows cadquery-ocp-novtk wheel with bundled DLLs.")
        command.extend(
            [
                "--collect-binaries",
                "OCP",
                "--add-binary",
                f"{libraries / '*.dll'}:cadquery_ocp_novtk.libs",
                "--copy-metadata",
                "cadquery-ocp-novtk",
            ]
        )
    else:
        command.extend(["--exclude-module", "OCP"])
    command.append(str(ROOT / "packaging/pyinstaller/entry.py"))
    subprocess.run(command, cwd=ROOT, env=_build_environment(), check=True)

    output_dir = output_root / "RobotEngineeringAssistant"
    contaminated = output_dir / "_internal/icuuc.dll"
    if contaminated.exists():
        raise SystemExit(
            "Unsafe build: a non-system icuuc.dll leaked into the package. "
            "Qt must use the compatible Windows system ICU."
        )
    audit_bundle(output_dir)
    if args.release_candidate:
        collect_notices(output_dir, ROOT)
        write_manifest(output_dir, app_version, args.with_step)
        archive = output_root / f"{stem}.zip"
        archive_bundle(output_dir, archive)
        print(archive)
    print(output_dir / "RobotEngineeringAssistant.exe")


if __name__ == "__main__":
    main()
