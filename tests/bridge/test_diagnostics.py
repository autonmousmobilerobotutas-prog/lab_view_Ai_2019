"""Diagnostic redaction and log hygiene tests."""
from __future__ import annotations

import json
import os

from labview_ai.bridge.adapter import AdapterResult
from labview_ai.bridge.diagnostics import (
    REDACTED,
    DiagnosticLog,
    clean_diagnostics,
    redact_text,
    redact_value,
)
from labview_ai.bridge.paths import WorkspaceLayout
from labview_ai.bridge.queue import JobQueue


class _SecretLeakingAdapter:
    name = "mock"
    produces_native_artifacts = False

    def available(self):
        return True, ()

    def build(self, context, *, timeout_seconds):
        return AdapterResult(
            state="failed",
            validation_level="NONE",
            diagnostics=(
                "AUTH_FAILED: token=abc123secret and password=hunter2",
                "Authorization: Bearer sk-verysecretvalue",
            ),
            error_code="AUTH_FAILED",
            metadata={"native_builder_invoked": False},
        )


def test_redact_text_removes_common_secret_patterns() -> None:
    cases = [
        "token=abc123secret",
        "api_key: sk-abcdefghijk",
        "password=hunter2",
        "Authorization: Bearer abcdefghijklmnop",
        "bearer abcdefghijklmnop",
    ]
    for text in cases:
        redacted = redact_text(text)
        assert "hunter2" not in redacted
        assert "abc123secret" not in redacted
        assert REDACTED in redacted


def test_redact_value_hides_secret_keys_recursively() -> None:
    cleaned = redact_value(
        {
            "token": "abc",
            "nested": {"password": "def", "note": "token=ghi"},
            "safe": "value",
            "items": [{"api_key": "jkl"}],
        }
    )
    assert cleaned["token"] == REDACTED
    assert cleaned["nested"]["password"] == REDACTED
    assert "<redacted>" in cleaned["nested"]["note"]
    assert cleaned["items"][0]["api_key"] == REDACTED
    assert cleaned["safe"] == "value"


def test_clean_diagnostics_bounds_count_and_redacts() -> None:
    diagnostics = tuple(f"token=secret{i}" for i in range(60))
    cleaned = clean_diagnostics(diagnostics)
    assert len(cleaned) == 50
    assert all("secret" not in item or REDACTED in item for item in cleaned)
    assert all("token=" not in item for item in cleaned)


def test_log_is_json_lines_and_redacted(tmp_path) -> None:
    path = tmp_path / "bridge.log"
    log = DiagnosticLog(path)
    log.event("attempt", token="abc123secret", note="password=hunter2")

    line = path.read_text(encoding="utf-8").strip()
    payload = json.loads(line)
    assert payload["event"] == "attempt"
    assert payload["token"] == REDACTED
    assert "hunter2" not in line
    assert "abc123secret" not in line
    # Windows chmod does not implement POSIX owner/group permission bits.
    if os.name != "nt":
        assert path.stat().st_mode & 0o777 == 0o600


def test_log_rotates_at_size_limit(tmp_path) -> None:
    path = tmp_path / "bridge.log"
    log = DiagnosticLog(path, max_bytes=120)
    for index in range(5):
        log.event("event", index=index)
    assert path.exists()
    assert path.with_name("bridge.log.1").exists()


def test_queue_result_and_log_redact_adapter_secrets(
    layout: WorkspaceLayout, add_spec
) -> None:
    queue = JobQueue(layout, _SecretLeakingAdapter())
    result = queue.submit(add_spec, approved=True, backend="mock")

    text = " | ".join(result.diagnostics)
    assert result.state == "failed"
    assert "abc123secret" not in text
    assert "hunter2" not in text
    assert "sk-verysecretvalue" not in text
    assert REDACTED in text

    log_text = layout.log_path(result.job_id).read_text(encoding="utf-8")
    assert "abc123secret" not in log_text
    assert "hunter2" not in log_text
    assert "sk-verysecretvalue" not in log_text


def test_log_does_not_store_the_full_spec(layout: WorkspaceLayout, add_spec) -> None:
    queue = JobQueue(layout, _SecretLeakingAdapter())
    result = queue.submit(add_spec, approved=True, backend="mock")
    log_text = layout.log_path(result.job_id).read_text(encoding="utf-8")
    assert "Sleep" not in log_text
    assert "front_panel" not in log_text
    assert "connections" not in log_text
