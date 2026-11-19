"""Job, result and status manifest validation tests."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from labview_ai.bridge.errors import JobValidationError, UnsafePathError
from labview_ai.bridge.ids import new_job_id
from labview_ai.bridge.manifests import JobEnvelope, JobStatus, ResultEnvelope
from labview_ai.bridge.queue import JobQueue


def _enqueue(queue: JobQueue, add_spec, job_id: str | None = None):
    return queue.enqueue(add_spec, approved=True, job_id=job_id)


def test_job_manifest_is_persisted_with_canonical_paths(
    queue: JobQueue, layout, add_spec
) -> None:
    enqueued = _enqueue(queue, add_spec)
    raw = layout.read_json(f"requests/{enqueued.job_id}/job.json")
    envelope = JobEnvelope.from_dict(raw)

    assert envelope.job_id == enqueued.job_id
    assert envelope.approved is True
    assert envelope.action == "generate_vi"
    assert envelope.backend == "mock"
    assert envelope.requested_target == "host"
    assert envelope.spec_relative_path == f"requests/{enqueued.job_id}/spec.json"
    assert envelope.spec_sha256 == enqueued.validation.sha256
    assert 0 < envelope.timeout_seconds <= 600

    status = JobStatus.from_dict(layout.read_json(f"requests/{enqueued.job_id}/status.json"))
    assert status.state == "queued"
    assert status.attempts == 0


def test_result_manifest_roundtrip(queue: JobQueue, layout, add_spec) -> None:
    result = queue.submit(add_spec, approved=True, backend="mock")
    raw = layout.read_json(f"results/{result.job_id}/result.json")
    parsed = ResultEnvelope.from_dict(raw)
    assert parsed == result
    assert parsed.mock_only is True
    assert parsed.state == "mock_only"
    assert parsed.validation_level == "NONE"
    assert all(not artifact.lower().endswith(".vi") for artifact in parsed.artifacts)


def test_manifest_rejects_unapproved_job(queue: JobQueue, layout, add_spec) -> None:
    enqueued = _enqueue(queue, add_spec)
    raw = layout.read_json(f"requests/{enqueued.job_id}/job.json")
    raw["approved"] = False
    envelope = JobEnvelope.from_dict(raw)
    with pytest.raises(JobValidationError, match="not approved"):
        envelope.require_approved()

    layout.write_json(f"requests/{enqueued.job_id}/job.json", raw, replace=True)
    with pytest.raises(JobValidationError) as excinfo:
        queue.load_queued(enqueued.job_id)
    assert "APPROVAL_REQUIRED" in str(excinfo.value.diagnostics)


@pytest.mark.parametrize(
    "path",
    [
        "/etc/passwd",
        "../spec.json",
        "requests/other/spec.json",
        "requests/{job_id}/../spec.json",
        "C:\\spec.json",
    ],
)
def test_manifest_rejects_unsafe_spec_paths(
    queue: JobQueue, layout, add_spec, path: str
) -> None:
    enqueued = _enqueue(queue, add_spec)
    raw = layout.read_json(f"requests/{enqueued.job_id}/job.json")
    raw["spec_relative_path"] = path.format(job_id=enqueued.job_id)
    with pytest.raises(JobValidationError):
        JobEnvelope.from_dict(raw)


def test_manifest_rejects_unknown_action_and_fields(
    queue: JobQueue, layout, add_spec
) -> None:
    enqueued = _enqueue(queue, add_spec)
    base = layout.read_json(f"requests/{enqueued.job_id}/job.json")

    bad_action = copy.deepcopy(base)
    bad_action["action"] = "run_shell"
    with pytest.raises(JobValidationError):
        JobEnvelope.from_dict(bad_action)

    extra = copy.deepcopy(base)
    extra["command"] = "powershell -c whoami"
    with pytest.raises(JobValidationError, match="unknown fields"):
        JobEnvelope.from_dict(extra)

    bad_target = copy.deepcopy(base)
    bad_target["requested_target"] = "gpu"
    with pytest.raises(JobValidationError):
        JobEnvelope.from_dict(bad_target)

    bad_backend = copy.deepcopy(base)
    bad_backend["backend"] = "magic"
    with pytest.raises(JobValidationError):
        JobEnvelope.from_dict(bad_backend)

    bad_timeout = copy.deepcopy(base)
    bad_timeout["timeout_seconds"] = 9999
    with pytest.raises(JobValidationError):
        JobEnvelope.from_dict(bad_timeout)


def test_persisted_spec_tampering_is_detected(queue: JobQueue, layout, add_spec) -> None:
    enqueued = _enqueue(queue, add_spec)
    changed = copy.deepcopy(add_spec)
    changed["vi"]["description"] = "changed after approval"
    layout.write_json(f"requests/{enqueued.job_id}/spec.json", changed, replace=True)

    with pytest.raises(JobValidationError) as excinfo:
        queue.load_queued(enqueued.job_id)
    assert "SPEC_HASH_MISMATCH" in str(excinfo.value.diagnostics)


def test_persisted_spec_symlink_is_rejected(
    queue: JobQueue, layout, add_spec, tmp_path: Path,
    make_symlink,
) -> None:
    enqueued = _enqueue(queue, add_spec)
    spec = layout.root / f"requests/{enqueued.job_id}/spec.json"
    spec.unlink()
    outside = tmp_path / "evil-spec.json"
    outside.write_text(json.dumps(add_spec), encoding="utf-8")
    make_symlink(outside, spec)

    with pytest.raises((UnsafePathError, JobValidationError)):
        queue.load_queued(enqueued.job_id)


def test_result_manifest_rejects_unsafe_artifacts(queue: JobQueue, add_spec) -> None:
    result = queue.submit(add_spec, approved=True, backend="mock")
    raw = result.to_dict()

    for path in ("/abs/report.json", "../report.json", "C:/report.json", "log\\.txt"):
        tampered = copy.deepcopy(raw)
        tampered["artifacts"] = [path]
        with pytest.raises(JobValidationError):
            ResultEnvelope.from_dict(tampered)


def test_result_manifest_rejects_fabricated_mock_vi(queue: JobQueue, add_spec) -> None:
    result = queue.submit(add_spec, approved=True, backend="mock")
    raw = result.to_dict()
    raw["artifacts"] = [f"generated/{result.job_id}/Add_Two_Numbers.vi"]
    with pytest.raises(JobValidationError) as excinfo:
        ResultEnvelope.from_dict(raw)
    assert "FABRICATED_VI_ARTIFACT" in str(excinfo.value.diagnostics)


def test_result_manifest_rejects_mock_completed(queue: JobQueue, add_spec) -> None:
    result = queue.submit(add_spec, approved=True, backend="mock")
    raw = result.to_dict()
    raw["state"] = "completed"
    raw["mock_only"] = False
    raw["validation_level"] = "BUILT"
    with pytest.raises(JobValidationError) as excinfo:
        ResultEnvelope.from_dict(raw)
    assert "FALSE_NATIVE_CLAIM" in str(excinfo.value.diagnostics)


def test_result_manifest_requires_native_validation_evidence() -> None:
    raw = {
        "protocol_version": "1.0",
        "job_id": new_job_id(),
        "state": "completed",
        "validation_level": "NONE",
        "artifacts": ["generated/x/Add.vi"],
        "diagnostics": [],
        "backend": "native",
        "builder_revision": "x",
        "spec_sha256": None,
        "created_at": "2026-01-01T00:00:00Z",
        "finished_at": "2026-01-01T00:00:01Z",
        "duration_seconds": 1.0,
        "mock_only": False,
        "native_builder_invoked": True,
        "error_code": None,
    }
    with pytest.raises(JobValidationError) as excinfo:
        ResultEnvelope.from_dict(raw)
    assert "MISSING_VALIDATION_EVIDENCE" in str(excinfo.value.diagnostics)


def test_status_manifest_roundtrip() -> None:
    status = JobStatus(
        job_id=new_job_id(),
        state="building",
        updated_at="2026-01-01T00:00:00Z",
        attempts=2,
        diagnostics=("working",),
    )
    assert JobStatus.from_dict(status.to_dict()) == status
    assert not status.is_final
