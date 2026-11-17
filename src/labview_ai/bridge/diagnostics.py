"""Bounded, redacted diagnostic logging.

Logs contain event names, hashes, states and short messages.  They must never
contain API keys, tokens, passwords or a full prompt.  Redaction happens before
anything is written, both in result diagnostics and in the JSON-lines log.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .util import system_clock, truncate

_SECRET_KEY = re.compile(
    r"(?i)^(?:token|secret|password|passwd|api[_-]?key|apikey|authorization|"
    r"cookie|credential|credentials|private[_-]?key|access[_-]?token|refresh[_-]?token)$"
)
_SECRET_TEXT_PATTERNS = (
    re.compile(r"(?i)\b(?:bearer|basic)\s+[A-Za-z0-9._~+/=\-]{6,}"),
    re.compile(
        r"(?i)\b(?:token|secret|password|passwd|api[_-]?key|authorization)"
        r"\s*[:=]\s*[^\s,;]{3,}"
    ),
    re.compile(r"\bsk-[A-Za-z0-9]{8,}\b"),
)
REDACTED = "<redacted>"
MAX_LOG_BYTES = 1024 * 1024


def redact_text(text: str, *, limit: int = 2000) -> str:
    value = truncate(str(text), limit)
    for pattern in _SECRET_TEXT_PATTERNS:
        value = pattern.sub(REDACTED, value)
    return value


def redact_value(value: Any, *, depth: int = 0) -> Any:
    if depth > 4:
        return "<depth-limited>"
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in list(value.items())[:40]:
            key_text = str(key)
            if _SECRET_KEY.match(key_text):
                cleaned[key_text] = REDACTED
            else:
                cleaned[key_text] = redact_value(item, depth=depth + 1)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [redact_value(item, depth=depth + 1) for item in value[:40]]
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    return redact_text(repr(value))


def clean_diagnostics(diagnostics: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    cleaned: list[str] = []
    for diagnostic in list(diagnostics)[:50]:
        text = redact_text(str(diagnostic))
        if text:
            cleaned.append(text)
    return tuple(cleaned)


class DiagnosticLog:
    """Append-only JSON-lines log for one job."""

    def __init__(self, path: Path, *, max_bytes: int = MAX_LOG_BYTES) -> None:
        self.path = path
        self.max_bytes = max_bytes
        self.last_error: str | None = None

    def event(self, event: str, *, level: str = "info", **fields: Any) -> None:
        payload: dict[str, Any] = {
            "ts": system_clock.now_iso(),
            "level": level,
            "event": event,
        }
        for key, value in fields.items():
            if _SECRET_KEY.match(str(key)):
                payload[str(key)] = REDACTED
            else:
                payload[str(key)] = redact_value(value)
        try:
            self._rotate_if_needed()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            line = (
                json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False)
                + "\n"
            ).encode("utf-8")
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, line)
            finally:
                os.close(fd)
            self.last_error = None
        except OSError as exc:
            self.last_error = truncate(str(exc), 200)

    def _rotate_if_needed(self) -> None:
        try:
            if self.path.exists() and self.path.stat().st_size > self.max_bytes:
                rotated = self.path.with_name(self.path.name + ".1")
                os.replace(self.path, rotated)
        except OSError:
            # A logging failure must never turn into a false build success.
            raise


def write_log_event(path: Path, event: str, **fields: Any) -> None:
    DiagnosticLog(path).event(event, **fields)
