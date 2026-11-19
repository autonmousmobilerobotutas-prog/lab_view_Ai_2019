"""Workspace confinement and atomic write tests."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from labview_ai.bridge.errors import BridgeError, UnsafePathError
from labview_ai.bridge.ids import validate_job_id
from labview_ai.bridge.paths import WorkspaceLayout, normalize_relative


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "../escape.json",
        "requests/../../escape.json",
        "/etc/passwd",
        "C:\\Windows\\system.ini",
        "C:/Windows/system.ini",
        "\\\\server\\share\\file",
        "//server/share",
        "requests//job.json",
        "requests/./job.json",
        ".",
        "..",
        "a\\b",
        "requests/\x00job.json",
    ],
)
def test_rejects_unsafe_relative_paths(layout: WorkspaceLayout, bad: str) -> None:
    with pytest.raises(UnsafePathError):
        layout.path_for(bad)


def test_normalize_relative_accepts_canonical_protocol_path() -> None:
    assert normalize_relative("results/abc/result.json") == "results/abc/result.json"


def test_job_id_cannot_be_used_as_a_path(layout: WorkspaceLayout) -> None:
    with pytest.raises(UnsafePathError):
        validate_job_id("../../etc")
    with pytest.raises(UnsafePathError):
        layout.spec_path("../../etc/passwd")
    with pytest.raises(UnsafePathError):
        layout.result_path("not-a-uuid")


def test_symlink_out_of_workspace_is_rejected(layout: WorkspaceLayout, tmp_path: Path, make_symlink) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.json").write_text("{}", encoding="utf-8")
    link = layout.root / "link"
    make_symlink(outside, link)

    with pytest.raises(UnsafePathError):
        layout.path_for("link/secret.json")
    with pytest.raises(UnsafePathError):
        layout.path_for("link")


def test_symlink_inside_workspace_is_also_not_followed(
    layout: WorkspaceLayout,
    make_symlink,
) -> None:
    target = layout.ensure_dir("requests")
    link = layout.root / "alias"
    make_symlink(target, link)

    with pytest.raises(UnsafePathError):
        layout.path_for("alias/job.json")


def test_symlinked_manifest_write_is_rejected(layout: WorkspaceLayout, tmp_path: Path, make_symlink) -> None:
    outside = tmp_path / "outside.json"
    outside.write_text("original", encoding="utf-8")
    (layout.root / "requests").mkdir()
    link = layout.root / "requests" / "job.json"
    make_symlink(outside, link)

    with pytest.raises(UnsafePathError):
        layout.write_json("requests/job.json", {"overwrite": True}, replace=True)
    assert outside.read_text(encoding="utf-8") == "original"


def test_no_clobber_write_preserves_existing_bytes(layout: WorkspaceLayout) -> None:
    layout.write_json("generated/keep.json", {"value": 1}, replace=False)
    before = (layout.root / "generated/keep.json").read_bytes()
    before_hash = hashlib.sha256(before).hexdigest()

    with pytest.raises(FileExistsError):
        layout.write_json("generated/keep.json", {"value": 2}, replace=False)

    after = (layout.root / "generated/keep.json").read_bytes()
    assert hashlib.sha256(after).hexdigest() == before_hash
    assert b'"value":2' not in after


def test_atomic_replace_updates_allowed_mutable_file(layout: WorkspaceLayout) -> None:
    layout.write_json("requests/status.json", {"state": "queued"}, replace=False)
    layout.write_json("requests/status.json", {"state": "building"}, replace=True)
    assert layout.read_json("requests/status.json") == {"state": "building"}


def test_read_size_limit_is_enforced(layout: WorkspaceLayout) -> None:
    layout.write_bytes("logs/job.log", b"x" * 5000)
    with pytest.raises(BridgeError):
        layout.read_bytes("logs/job.log", max_bytes=100)


def test_relative_to_workspace_roundtrip(layout: WorkspaceLayout) -> None:
    path = layout.path_for("results/example/result.json")
    assert layout.relative_to_workspace(path) == "results/example/result.json"


def test_relative_to_workspace_rejects_outside_path(
    layout: WorkspaceLayout, tmp_path: Path
) -> None:
    with pytest.raises(UnsafePathError):
        layout.relative_to_workspace(tmp_path / "elsewhere.json")


def test_workspace_root_is_resolved(tmp_path: Path, make_symlink) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    alias = tmp_path / "alias"
    make_symlink(root, alias)
    layout = WorkspaceLayout(alias)
    assert layout.root == root.resolve()
