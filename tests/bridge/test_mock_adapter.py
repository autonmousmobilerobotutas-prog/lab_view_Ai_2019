"""MOCK_ONLY adapter truthfulness tests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from labview_ai.bridge.adapter import AdapterResult
from labview_ai.bridge.mock_adapter import MockBuilderAdapter, MockOptions
from labview_ai.bridge.paths import WorkspaceLayout
from labview_ai.bridge.queue import JobQueue


class _FalseValidationAdapter:
    name = "mock"
    produces_native_artifacts = False

    def available(self):
        return True, ()

    def build(self, context, *, timeout_seconds):
        return AdapterResult(
            state="mock_only",
            validation_level="BUILT",
            diagnostics=("pretending to be native",),
            metadata={"native_builder_invoked": False},
        )


def test_mock_job_is_explicitly_mock_only(layout, add_spec) -> None:
    queue = JobQueue(layout, MockBuilderAdapter())
    result = queue.submit(add_spec, approved=True, backend="mock")

    assert result.state == "mock_only"
    assert result.mock_only is True
    assert result.validation_level == "NONE"
    assert result.native_builder_invoked is False
    assert result.error_code is None
    assert len(result.artifacts) == 1
    assert result.artifacts[0].endswith(".json")
    assert not any(artifact.lower().endswith(".vi") for artifact in result.artifacts)

    report_path = layout.path_for(result.artifacts[0])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["mock_only"] is True
    assert report["executable_vi_produced"] is False
    assert report["native_builder_invoked"] is False
    assert report["validation"]["level"] == "NONE"
    assert "not a LabVIEW VI" in report["note"]
    assert report["planned_nodes"][0]["native_class_name"] is None
    assert report["planned_nodes"][0]["native_verified"] is False


def test_mock_never_creates_a_vi_anywhere_in_workspace(layout, add_spec) -> None:
    queue = JobQueue(layout, MockBuilderAdapter())
    result = queue.submit(add_spec, approved=True, backend="mock")
    assert result.state == "mock_only"
    assert list(layout.root.rglob("*.vi")) == []
    assert list(layout.root.rglob("*.lvproj")) == []
    assert not (layout.root / "generated").exists()


def test_mock_does_not_touch_an_existing_original_vi(
    workspace: Path, tmp_path: Path, add_spec
) -> None:
    layout = WorkspaceLayout(workspace)
    original = tmp_path / "original.vi"
    original.write_bytes(b"pretend existing project VI bytes")
    original_hash = hashlib.sha256(original.read_bytes()).hexdigest()
    generated_original = layout.root / "generated/original.vi"
    generated_original.parent.mkdir(parents=True)
    generated_original.write_bytes(b"existing generated artifact")
    generated_hash = hashlib.sha256(generated_original.read_bytes()).hexdigest()

    result = JobQueue(layout, MockBuilderAdapter()).submit(
        add_spec, approved=True, backend="mock"
    )
    assert result.state == "mock_only"
    assert hashlib.sha256(original.read_bytes()).hexdigest() == original_hash
    assert hashlib.sha256(generated_original.read_bytes()).hexdigest() == generated_hash


def test_mock_simulated_failure_does_not_create_artifacts(layout, add_spec) -> None:
    queue = JobQueue(layout, MockBuilderAdapter(MockOptions(simulate="fail")))
    result = queue.submit(add_spec, approved=True, backend="mock")

    assert result.state == "failed"
    assert result.validation_level == "NONE"
    assert result.artifacts == ()
    assert "MOCK_SIMULATED_FAILURE" in " | ".join(result.diagnostics)
    assert list(layout.root.rglob("*.vi")) == []


def test_mock_adapter_error_is_sanitized(layout, add_spec) -> None:
    queue = JobQueue(layout, MockBuilderAdapter(MockOptions(simulate="error")))
    result = queue.submit(add_spec, approved=True, backend="mock")

    assert result.state == "failed"
    assert result.validation_level == "NONE"
    text = " | ".join(result.diagnostics)
    assert "BUILD_INTERNAL_ERROR" in text
    assert "should-not-leak" not in text
    assert "<redacted>" in text
    log_path = layout.log_path(result.job_id)
    assert "should-not-leak" not in log_path.read_text(encoding="utf-8")


def test_mock_cannot_claim_native_validation(layout, add_spec) -> None:
    queue = JobQueue(layout, _FalseValidationAdapter())
    result = queue.submit(add_spec, approved=True, backend="mock")

    assert result.state == "failed"
    assert result.validation_level == "NONE"
    text = " | ".join(result.diagnostics)
    assert "FALSE_VALIDATION_CLAIM" in text
    assert result.artifacts == ()


def test_mock_artifact_listing_cannot_be_reused_as_vi(layout, add_spec) -> None:
    queue = JobQueue(layout, MockBuilderAdapter())
    result = queue.submit(add_spec, approved=True, backend="mock")
    for artifact in result.artifacts:
        assert Path(artifact).suffix == ".json"
        assert layout.path_for(artifact).is_file()
