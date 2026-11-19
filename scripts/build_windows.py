"""Build the Windows one-folder app from a controlled dependency environment."""
import argparse
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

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
    if sys.platform != 'win32':
        raise SystemExit('Build the Windows executable on Windows.')
    parser = argparse.ArgumentParser()
    parser.add_argument("--with-step", action="store_true", help="bundle the optional OCP converter")
    args = parser.parse_args()
    command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir',
               '--windowed', '--name', 'RobotEngineeringAssistant',
               '--paths', str(ROOT / 'src'), '--collect-submodules', 'labview_ai',
               '--collect-data', 'labview_ai', '--collect-data', 'jsonschema_specifications',
               '--copy-metadata', 'labview-ai-copilot-2019',
               '--distpath', str(ROOT / 'dist/windows'),
               '--workpath', str(ROOT / 'build/windows'),
               '--specpath', str(ROOT / 'build')]
    if args.with_step:
        spec = importlib.util.find_spec("OCP")
        if spec is None or not spec.origin:
            raise SystemExit("Install the project's 'cad' extra before building with STEP support.")
        libraries = Path(spec.origin).parent.parent / "cadquery_ocp_novtk.libs"
        if not libraries.is_dir():
            raise SystemExit("Expected the Windows cadquery-ocp-novtk wheel with bundled DLLs.")
        command.extend([
            "--collect-binaries", "OCP",
            "--add-binary", f"{libraries / '*.dll'}:cadquery_ocp_novtk.libs",
            "--copy-metadata", "cadquery-ocp-novtk",
        ])
    else:
        command.extend(["--exclude-module", "OCP"])
    command.append(str(ROOT / 'packaging/pyinstaller/entry.py'))
    subprocess.run(command, cwd=ROOT, env=_build_environment(), check=True)

    output_dir = ROOT / "dist/windows/RobotEngineeringAssistant"
    contaminated = output_dir / "_internal/icuuc.dll"
    if contaminated.exists():
        raise SystemExit(
            "Unsafe build: a non-system icuuc.dll leaked into the package. "
            "Qt must use the compatible Windows system ICU."
        )
    print(output_dir / "RobotEngineeringAssistant.exe")

if __name__ == '__main__':
    main()
