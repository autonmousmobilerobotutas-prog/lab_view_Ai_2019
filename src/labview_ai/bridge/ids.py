"""Job and artifact identifiers.

Job IDs are canonical lowercase UUIDs.  They are used as directory names, so
the format check is part of path safety, not just cosmetics.  VI filenames are
derived only from the schema-constrained VI name; no caller-supplied path ever
reaches the filesystem.
"""
from __future__ import annotations

import re
import uuid

from .errors import UnsafePathError

JOB_ID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
VI_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")


def new_job_id() -> str:
    return str(uuid.uuid4())


def validate_job_id(value: str) -> str:
    if not isinstance(value, str):
        raise UnsafePathError("job ID must be a string")
    if not JOB_ID_PATTERN.fullmatch(value):
        raise UnsafePathError("job ID must be a canonical lowercase UUID")
    return value


def validate_sha256(value: str) -> str:
    if not isinstance(value, str) or not SHA256_PATTERN.fullmatch(value):
        raise UnsafePathError("value must be 64 lowercase hexadecimal characters")
    return value


def safe_vi_filename(vi_name: str) -> str:
    """Return the controlled output filename for a schema-approved VI name."""

    if not isinstance(vi_name, str) or not VI_NAME_PATTERN.fullmatch(vi_name):
        raise UnsafePathError("VI name is not safe for an output filename")
    return f"{vi_name}.vi"
