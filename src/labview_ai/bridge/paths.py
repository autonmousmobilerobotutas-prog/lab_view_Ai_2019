"""Workspace confinement and atomic, non-destructive file writes.

The bridge never accepts absolute paths, ``..`` segments, backslash paths or
symbolic-link components from untrusted input.  All files live under a single
resolved workspace root and are published with a temporary file plus atomic
replace.  Job manifests and results are created with a no-clobber operation so
an existing original can never be silently overwritten.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from .errors import BridgeError, UnsafePathError
from .util import canonical_json_bytes, truncate

MAX_JSON_BYTES = 1024 * 1024
_WINDOWS_ABSOLUTE = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\)")


def normalize_relative(relative: str) -> str:
    """Validate a protocol path and return its canonical POSIX form.

    This check is intentionally stricter than the operating system: only
    forward slashes, non-empty segments and no ``.``/``..`` are allowed.
    """

    if not isinstance(relative, str) or not relative:
        raise UnsafePathError("path must be a non-empty string")
    if "\x00" in relative:
        raise UnsafePathError("path contains a NUL byte")
    if relative.startswith(("/", "\\")) or _WINDOWS_ABSOLUTE.match(relative):
        raise UnsafePathError(f"absolute paths are not permitted: {relative!r}")
    if "\\" in relative:
        raise UnsafePathError(f"backslash paths are not permitted: {relative!r}")
    parts = relative.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise UnsafePathError(f"path traversal or empty segment is not permitted: {relative!r}")
    if len(relative) > 512:
        raise UnsafePathError("path is unreasonably long")
    return "/".join(parts)


def atomic_write_bytes(path: Path, data: bytes, *, replace: bool, fsync: bool = True) -> None:
    """Write ``data`` to ``path`` via a same-directory temporary file.

    ``replace=False`` is a no-clobber publish: it fails with ``FileExistsError``
    rather than overwriting an existing file.  This is what protects queued
    manifests, results and any pre-existing VI from accidental replacement.
    """

    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            if fsync:
                os.fsync(handle.fileno())
        if replace:
            os.replace(tmp_path, path)
        elif os.name == "nt":
            # On Windows rename refuses to replace an existing destination.
            os.rename(tmp_path, path)
        else:
            # A hard link is an atomic create-if-absent publish on POSIX.
            os.link(tmp_path, path)
            tmp_path.unlink()
        if fsync and os.name != "nt":
            _fsync_directory(parent)
    finally:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass


def _fsync_directory(directory: Path) -> None:
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


class WorkspaceLayout:
    """Resolved workspace root plus the protocol's fixed relative paths."""

    def __init__(self, root: str | Path, *, create: bool = True) -> None:
        raw = Path(root).expanduser()
        if not raw.is_absolute():
            raw = Path.cwd() / raw
        if create:
            try:
                raw.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise UnsafePathError(f"cannot create workspace root: {exc}") from exc
        if not raw.is_dir():
            raise UnsafePathError(f"workspace root is not a directory: {raw}")
        try:
            self._root = raw.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise UnsafePathError(f"cannot resolve workspace root: {exc}") from exc

    @property
    def root(self) -> Path:
        return self._root

    # ------------------------------------------------------------------ paths
    def ensure_relative(self, relative: str) -> str:
        return normalize_relative(relative)

    def path_for(self, relative: str, *, must_exist: bool = False) -> Path:
        """Resolve a protocol path, rejecting escapes and symlink components."""

        normalized = normalize_relative(relative)
        candidate = self._root.joinpath(*normalized.split("/"))
        self._reject_symlink_components(candidate)
        try:
            resolved = candidate.resolve(strict=False)
        except (OSError, RuntimeError) as exc:
            raise UnsafePathError(f"cannot resolve path safely: {exc}") from exc
        if resolved != self._root and self._root not in resolved.parents:
            raise UnsafePathError("path escapes the configured workspace")
        if must_exist and not resolved.exists():
            raise FileNotFoundError(f"workspace path does not exist: {normalized}")
        return resolved

    def _reject_symlink_components(self, candidate: Path) -> None:
        current = self._root
        for part in candidate.relative_to(self._root).parts:
            current = current / part
            try:
                if current.is_symlink():
                    raise UnsafePathError(
                        "symbolic links inside the workspace are not followed"
                    )
            except OSError as exc:
                raise UnsafePathError(f"cannot inspect path component: {exc}") from exc

    def ensure_dir(self, relative: str) -> Path:
        target = self.path_for(relative)
        target.mkdir(parents=True, exist_ok=True)
        # Re-check after creation to catch a planted symlink as best we can.
        self.path_for(relative)
        return target

    def relative_to_workspace(self, path: str | Path) -> str:
        try:
            resolved = Path(path).resolve(strict=False)
        except (OSError, RuntimeError) as exc:
            raise UnsafePathError(f"cannot resolve path: {exc}") from exc
        if resolved != self._root and self._root not in resolved.parents:
            raise UnsafePathError("path escapes the configured workspace")
        return resolved.relative_to(self._root).as_posix()

    # ------------------------------------------------------------------- I/O
    def write_bytes(self, relative: str, data: bytes, *, replace: bool = False) -> Path:
        target = self.path_for(relative)
        if target.exists() and target.is_dir():
            raise BridgeError(f"refusing to replace a directory: {relative}")
        try:
            atomic_write_bytes(target, data, replace=replace)
        except FileExistsError:
            raise
        except OSError as exc:
            raise BridgeError(f"atomic write failed for {relative}: {exc}") from exc
        return target

    def write_json(self, relative: str, value: Any, *, replace: bool = False) -> Path:
        try:
            payload = canonical_json_bytes(value) + b"\n"
        except (TypeError, ValueError) as exc:
            raise BridgeError(f"value is not JSON serializable: {exc}") from exc
        return self.write_bytes(relative, payload, replace=replace)

    def read_bytes(self, relative: str, *, max_bytes: int = MAX_JSON_BYTES) -> bytes:
        target = self.path_for(relative, must_exist=True)
        if not target.is_file():
            raise BridgeError(f"workspace path is not a regular file: {relative}")
        try:
            size = target.stat().st_size
        except OSError as exc:
            raise BridgeError(f"cannot stat {relative}: {exc}") from exc
        if size > max_bytes:
            raise BridgeError(
                f"file {relative} exceeds the {max_bytes}-byte limit"
            )
        try:
            return target.read_bytes()
        except OSError as exc:
            raise BridgeError(f"cannot read {relative}: {exc}") from exc

    def read_json(self, relative: str, *, max_bytes: int = MAX_JSON_BYTES) -> Any:
        raw = self.read_bytes(relative, max_bytes=max_bytes)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BridgeError(f"invalid JSON in {relative}: {truncate(str(exc), 200)}") from exc

    # --------------------------------------------------------------- objects
    def request_dir(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"requests/{validate_job_id(job_id)}")

    def spec_path(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"requests/{validate_job_id(job_id)}/spec.json")

    def job_path(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"requests/{validate_job_id(job_id)}/job.json")

    def status_path(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"requests/{validate_job_id(job_id)}/status.json")

    def lease_path(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"requests/{validate_job_id(job_id)}/.lease")

    def result_dir(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"results/{validate_job_id(job_id)}")

    def result_path(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"results/{validate_job_id(job_id)}/result.json")

    def staging_dir(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"staging/{validate_job_id(job_id)}")

    def generated_dir(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"generated/{validate_job_id(job_id)}")

    def mock_dir(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"results/{validate_job_id(job_id)}/mock")

    def log_path(self, job_id: str) -> Path:
        from .ids import validate_job_id

        return self.path_for(f"logs/{validate_job_id(job_id)}/bridge.log")

    def index_path(self, idempotency_key: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{64}", idempotency_key):
            raise UnsafePathError("idempotency key must be 64 lowercase hex characters")
        return self.path_for(f"index/{idempotency_key}.json")

    def quarantine_root(self, job_id: str, stamp: str) -> Path:
        from .ids import validate_job_id

        safe_stamp = re.sub(r"[^0-9A-Za-z]+", "", stamp)[:32] or "recovered"
        return self.path_for(f"quarantine/{validate_job_id(job_id)}/{safe_stamp}")
