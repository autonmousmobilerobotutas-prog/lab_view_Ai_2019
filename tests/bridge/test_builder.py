"""BuilderPort fail-closed behavior tests."""
from __future__ import annotations

import copy
import inspect
from pathlib import Path

import pytest

from labview_ai.bridge.builder import BridgeBuilder, _to_build_result
from labview_ai.bridge.mock_adapter import MockOptions


def _builder(workspace: Path, **kwargs) -> BridgeBuilder:
    kwargs.setdefault("platform_name", "Linux")
    return BridgeBuilder(workspace, **kwargs)


def test_approval_is_required_and_nothing_is_queued(workspace: Path, add_spec) -> None:
    builder = _builder(workspace)
    result = builder.build(add_spec, approved=False)

    assert result.state == "blocked"
    assert result.validation_level == "NONE"
    assert result.artifacts == ()
    assert "APPROVAL_REQUIRED" in " | ".join(result.diagnostics)
    assert not (workspace / "requests").exists()
    assert not (workspace / "results").exists()


@pytest.mark.parametrize("value", [1, "yes", None])
def test_truthy_non_bool_approval_is_rejected(workspace: Path, add_spec, value) -> None:
    builder = _builder(workspace)
    result = builder.build(add_spec, approved=value)
    assert result.state == "blocked"
    assert "APPROVAL_REQUIRED" in " | ".join(result.diagnostics)


def test_non_mapping_spec_is_blocked(workspace: Path) -> None:
    builder = _builder(workspace)
    result = builder.build(None, approved=True)  # type: ignore[arg-type]
    assert result.state == "blocked"
    assert "SPEC_INVALID" in " | ".join(result.diagnostics)


def test_untrusted_node_is_blocked_before_queueing(workspace: Path, add_spec) -> None:
    builder = _builder(workspace)
    bad = copy.deepcopy(add_spec)
    bad["nodes"][0]["key"] = "invented.native.call"
    result = builder.build(bad, approved=True)

    assert result.state == "blocked"
    assert "UNKNOWN_NODE" in " | ".join(result.diagnostics)
    assert not (workspace / "requests").exists()


def test_unsupported_myrio_target_is_blocked(workspace: Path, add_spec) -> None:
    builder = _builder(workspace)
    myrio = copy.deepcopy(add_spec)
    myrio["vi"]["target"] = "myrio_rt"
    result = builder.build(myrio, approved=True)

    assert result.state == "blocked"
    text = " | ".join(result.diagnostics)
    assert "TARGET_NOT_SUPPORTED" in text
    assert "myRIO" not in text or "verified builder" in text
    assert not (workspace / "requests").exists()


def test_native_backend_is_blocked_and_does_not_fall_back_to_mock(
    workspace: Path, add_spec
) -> None:
    builder = _builder(workspace, backend="native")
    result = builder.build(add_spec, approved=True)

    assert result.state == "blocked"
    assert result.validation_level == "NONE"
    assert result.artifacts == ()
    text = " | ".join(result.diagnostics)
    assert "NATIVE_BUILDER_UNAVAILABLE" in text
    assert "NATIVE_RUNNER_NOT_IMPLEMENTED" in text
    assert "MOCK_ONLY" not in text
    assert not (workspace / "requests").exists()
    assert not (workspace / "results").exists()


def test_auto_backend_on_linux_is_explicitly_mock_only(workspace: Path, add_spec) -> None:
    builder = _builder(workspace, backend="auto")
    assert builder.backend == "mock"
    assert builder.mock_only is True
    result = builder.build(add_spec, approved=True)

    assert result.state == "mock_only"
    assert result.validation_level == "NONE"
    assert result.artifacts
    assert "MOCK_ONLY" in " | ".join(result.diagnostics)
    assert "native LabVIEW 2019 builder is unavailable" in " | ".join(result.diagnostics)
    assert list(workspace.rglob("*.vi")) == []


def test_explicit_mock_backend_is_labelled(workspace: Path, add_spec) -> None:
    builder = _builder(workspace, backend="mock")
    result = builder.build(add_spec, approved=True)
    assert result.state == "mock_only"
    assert "explicitly requested" in " | ".join(result.diagnostics)


def test_missing_schema_fails_closed(workspace: Path, add_spec, tmp_path: Path) -> None:
    builder = _builder(workspace, schema_path=tmp_path / "missing-schema.json")
    result = builder.build(add_spec, approved=True)

    assert result.state == "blocked"
    assert "SCHEMA_UNAVAILABLE" in " | ".join(result.diagnostics)
    assert not (workspace / "requests").exists()


def test_builder_reports_native_is_unverified(workspace: Path) -> None:
    builder = _builder(workspace)
    described = builder.describe()
    assert described["backend"] == "mock"
    assert described["mock_only"] is True
    assert described["native_available"] is False
    assert described["native_verified"] is False
    assert described["native_diagnostics"]


def test_builder_exposes_builder_port_shape(workspace: Path) -> None:
    builder = _builder(workspace)
    signature = inspect.signature(builder.build)
    assert list(signature.parameters) == ["spec", "approved"]
    assert signature.parameters["approved"].kind is inspect.Parameter.KEYWORD_ONLY
    assert signature.parameters["approved"].default is False


def test_builder_recovery_delegates_to_queue(workspace: Path, add_spec) -> None:
    builder = _builder(workspace)
    enqueued = builder.queue.enqueue(add_spec, approved=True, backend="mock")
    recovered = builder.recover()
    assert len(recovered) == 1
    assert recovered[0].job_id == enqueued.job_id
    assert recovered[0].error_code == "INTERRUPTED_BEFORE_BUILD"
    assert builder.result(enqueued.job_id) is not None


def test_builder_rejects_unknown_backend(workspace: Path) -> None:
    with pytest.raises(ValueError):
        BridgeBuilder(workspace, backend="cloud")


def test_build_result_mapping_never_upgrades_mock() -> None:
    from labview_ai.bridge.manifests import ResultEnvelope

    result = ResultEnvelope(
        job_id="11111111-1111-4111-8111-111111111111",
        state="mock_only",
        validation_level="NONE",
        artifacts=(),
        diagnostics=("mock",),
        backend="mock",
        builder_revision="bridge-0.1.0",
        spec_sha256=None,
        created_at="2026-01-01T00:00:00Z",
        finished_at="2026-01-01T00:00:01Z",
        duration_seconds=1.0,
        mock_only=True,
        native_builder_invoked=False,
        error_code=None,
    )
    mapped = _to_build_result(result)
    assert mapped.state == "mock_only"
    assert mapped.validation_level == "NONE"


def test_mock_options_notes_are_preserved(workspace: Path, add_spec) -> None:
    builder = _builder(
        workspace, backend="mock", mock_options=MockOptions(notes=("custom note",))
    )
    result = builder.build(add_spec, approved=True)
    assert "custom note" in " | ".join(result.diagnostics)
