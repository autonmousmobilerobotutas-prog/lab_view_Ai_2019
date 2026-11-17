"""Small, dependency-free helpers shared by the bridge modules."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any, Protocol


class Clock(Protocol):
    """Injectable clock so timestamp and timeout behaviour can be tested."""

    def now_iso(self) -> str: ...
    def monotonic(self) -> float: ...
    def wall_time(self) -> float: ...


class SystemClock:
    def now_iso(self) -> str:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def monotonic(self) -> float:
        """Elapsed-time clock for in-process timeouts; never persisted."""
        return time.monotonic()

    def wall_time(self) -> float:
        """UTC wall clock for persisted lease expiry, so restarts compare sensibly."""
        return time.time()


system_clock = SystemClock()


def canonical_json_bytes(value: Any) -> bytes:
    """Deterministic JSON used for hashes and idempotency keys."""

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(value: Any) -> str:
    return sha256_hex(canonical_json_bytes(value))


def truncate(text: str, limit: int = 2000) -> str:
    text = str(text)
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)] + "..."


def exception_summary(exc: BaseException) -> str:
    """Return a bounded, non-traceback description safe for result manifests."""

    name = type(exc).__name__
    message = truncate(str(exc).strip(), 300)
    return f"{name}: {message}" if message else name
