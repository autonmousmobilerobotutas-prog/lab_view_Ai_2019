"""Version resources, bundle checks and portable Windows RC archives."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import struct
from importlib.metadata import distributions
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from packaging.version import Version

EXECUTABLE = "RobotEngineeringAssistant.exe"
MANIFEST = "bundle-manifest.json"
_PRIVATE_SUFFIXES = {
    ".vi",
    ".lvproj",
    ".lvlib",
    ".lvclass",
    ".lvbitx",
    ".pdf",
    ".cad",
    ".step",
    ".stp",
    ".stl",
    ".obj",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".key",
    ".pfx",
    ".p12",
    ".gguf",
    ".onnx",
    ".safetensors",
    ".pem",
    ".crt",
    ".cer",
    ".docx",
    ".xlsx",
    ".zip",
}
_PRIVATE_NAMES = re.compile(
    r"^\.env(?:\.|$)|credential|client[_-]?secret|oauth.*\.json|"
    r"^(?:ni.*|labview.*)\.dll$",
    re.IGNORECASE,
)


def audit_bundle(bundle: Path) -> tuple[Path, ...]:
    paths = []
    for entry in bundle.rglob("*"):
        name = entry.name.casefold()
        relative = entry.relative_to(bundle)
        standard_data = relative.as_posix().casefold() in {
            "_internal/certifi/cacert.pem",
            "_internal/base_library.zip",
        }
        if (
            entry.is_symlink()
            or getattr(entry, "is_junction", lambda: False)()
            or _PRIVATE_NAMES.search(name)
            or entry.suffix.casefold() in _PRIVATE_SUFFIXES
            and not standard_data
            or name == "icuuc.dll"
        ):
            raise ValueError(f"Unexpected bundle file: {relative.as_posix()}")
        if entry.is_file():
            paths.append(entry)
    if not (bundle / EXECUTABLE).is_file():
        raise ValueError("The Windows executable is absent from the bundle.")
    return tuple(sorted(paths))


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_manifest(bundle: Path, version: str, step: bool) -> Path:
    files = {
        path.relative_to(bundle).as_posix(): _digest(path)
        for path in audit_bundle(bundle)
        if path.name != MANIFEST
    }
    manifest = bundle / MANIFEST
    manifest.write_text(
        json.dumps(
            {
                "version": version,
                "architecture": "win-amd64",
                "distribution": "internal release candidate",
                "cad_formats": ["STL", "OBJ", "STEP"] if step else ["STL", "OBJ"],
                "files": files,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return manifest


def archive_bundle(bundle: Path, archive: Path) -> None:
    if archive.resolve().is_relative_to(bundle.resolve()):
        raise ValueError("The archive must be outside the app bundle.")
    files = audit_bundle(bundle)
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=6) as result:
        for path in files:
            info = ZipInfo(f"{bundle.name}/{path.relative_to(bundle).as_posix()}")
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with path.open("rb") as source, result.open(info, "w") as destination:
                shutil.copyfileobj(source, destination)


def collect_notices(bundle: Path, build_root: Path) -> None:
    """Copy wheel-supplied texts and record missing evidence for human review."""
    root = bundle / "ThirdPartyNotices"
    root.mkdir(exist_ok=True)
    inventory = []
    for dist in sorted(distributions(), key=lambda item: item.metadata["Name"].casefold()):
        name = dist.metadata["Name"]
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", name):
            continue
        notices = []
        for entry in sorted(dist.files or []):
            parts = entry.parts
            if not parts or not parts[0].endswith(".dist-info") or ".." in parts:
                continue
            if entry.suffix.casefold() not in {"", ".txt", ".md", ".rst"} or not re.match(
                r"(?:license|licence|copying|notice)", entry.name, re.I
            ):
                continue
            source = Path(dist.locate_file(entry))
            if not source.is_file():
                continue
            target = root.joinpath(name, *parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            notices.append(target.relative_to(root).as_posix())
        inventory.append(
            {
                "package": name,
                "version": dist.version,
                "license_expression": dist.metadata.get("License-Expression", ""),
                "license_classifiers": [
                    item
                    for item in dist.metadata.get_all("Classifier", [])
                    if item.startswith("License ::")
                ],
                "wheel_notice_files": notices,
            }
        )
    (root / "build-environment.json").write_text(
        json.dumps(
            {
                "scope": "Build environment, not an exact redistribution bill of materials",
                "packages": inventory,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for filename in ("FIRST_RUN.md", "REDISTRIBUTION_REVIEW.md"):
        shutil.copyfile(build_root / "packaging" / filename, bundle / filename)
    if (build_root / "LICENSE").is_file():
        shutil.copyfile(build_root / "LICENSE", bundle / "LICENSE")


def pe_version_resource(version: str) -> str:
    parsed = Version(version)
    release = (parsed.release + (0, 0, 0))[:3]
    numeric = (*release, parsed.pre[1] if parsed.pre else 0)
    flags = "0x2" if parsed.is_prerelease else "0x0"
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numeric}, prodvers={numeric}, mask=0x3f, flags={flags},
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('FileDescription', 'Robot Engineering Assistant'),
    StringStruct('ProductName', 'Robot Engineering Assistant'),
    StringStruct('FileVersion', '{parsed}'),
    StringStruct('ProductVersion', '{parsed}'),
    StringStruct('OriginalFilename', '{EXECUTABLE}')
  ])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"""


def icon_bytes() -> bytes:
    """Original 32 px BGRA app mark with a clear robot silhouette."""
    size = 32
    pixels = bytearray()
    for y in reversed(range(size)):
        for x in range(size):
            color = (0, 0, 0, 0)
            if 1 <= x <= 30 and 1 <= y <= 30 and (4 <= x <= 27 or 4 <= y <= 27):
                color = (52, 35, 21, 255)
            if (6 <= x <= 25 and 10 <= y <= 24) or (3 <= x <= 28 and 15 <= y <= 19):
                color = (224, 165, 69, 255)
            if (14 <= x <= 17 and 5 <= y <= 10) or (12 <= x <= 19 and 3 <= y <= 5):
                color = (224, 165, 69, 255)
            if (10 <= x <= 13 or 18 <= x <= 21) and 14 <= y <= 18:
                color = (52, 35, 21, 255)
            if 12 <= x <= 19 and 21 <= y <= 22:
                color = (52, 35, 21, 255)
            pixels.extend(color)
    bitmap = struct.pack("<IiiHHIIiiII", 40, size, 2 * size, 1, 32, 0, len(pixels), 0, 0, 0, 0)
    payload = bitmap + pixels + b"\0" * (4 * size)
    return struct.pack("<HHHBBBBHHII", 0, 1, 1, size, size, 0, 0, 1, 32, len(payload), 22) + payload
