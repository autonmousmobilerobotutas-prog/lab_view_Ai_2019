import hashlib
import importlib.util
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "windows_release", ROOT / "scripts/windows_release.py"
)
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


@pytest.mark.parametrize(
    "relative",
    [
        "_internal/niFpga.dll",
        "_internal/manual.pdf",
        "data/sources.sqlite3",
        "client_secret_team.json",
        "_internal/robot.step",
        ".env.local",
        "_internal/private.pem",
    ],
)
def test_bundle_audit_rejects_private_or_unauthorized_file(tmp_path, relative):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "RobotEngineeringAssistant.exe").write_bytes(b"fake executable")
    entry = bundle / relative
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_bytes(b"private")
    with pytest.raises(ValueError, match="Unexpected bundle file"):
        release.audit_bundle(bundle)


def test_archive_is_repeatable_and_has_version_and_checksums(tmp_path):
    bundle = tmp_path / "RobotEngineeringAssistant"
    bundle.mkdir()
    executable = bundle / "RobotEngineeringAssistant.exe"
    executable.write_bytes(b"executable")
    manifest = release.write_manifest(bundle, "0.2.0rc1", True)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data["distribution"] == "internal release candidate"
    assert (
        data["files"]["RobotEngineeringAssistant.exe"]
        == hashlib.sha256(executable.read_bytes()).hexdigest()
    )
    archive = tmp_path / "candidate.zip"
    release.archive_bundle(bundle, archive)
    first = archive.read_bytes()
    release.archive_bundle(bundle, archive)
    assert archive.read_bytes() == first
    with ZipFile(archive) as candidate:
        assert "RobotEngineeringAssistant/bundle-manifest.json" in candidate.namelist()


def test_version_metadata_distinguishes_prerelease():
    resource = release.pe_version_resource("0.2.0rc1")
    assert "filevers=(0, 2, 0, 1)" in resource
    assert "flags=0x2" in resource
    assert "0.2.0rc1" in resource
    assert release.icon_bytes().startswith(b"\x00\x00\x01\x00")
