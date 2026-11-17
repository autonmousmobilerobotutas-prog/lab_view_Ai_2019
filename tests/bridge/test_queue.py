"""Queue durability, idempotency, timeout, status and recovery tests."""
from __future__ import annotations

import copy
import json
import threading
import time

import pytest

from labview_ai.bridge.adapter import AdapterResult
from labview_ai.bridge.errors import JobInProgressError, JobNotFoundError
from labview_ai.bridge.ids import new_job_id
from labview_ai.bridge.mock_adapter import MockBuilderAdapter, MockOptions
from labview_ai.bridge.paths import WorkspaceLayout
from labview_ai.bridge.queue import LEASE_GRACE_SECONDS, JobQueue

FIXED_JOB_ID = "11111111-1111-4111-8111-111111111111"
SECOND_JOB_ID = "22222222-2222-4222-8222-222222222222"


def _queue(layout: WorkspaceLayout, options: MockOptions | None = None) -> JobQueue:
    return JobQueue(layout, MockBuilderAdapter(options))


def test_enqueue_writes_job_before_running(layout, add_spec) -> None:
    queue = _queue(layout)
    enqueued = queue.enqueue(add_spec, approved=True, backend="mock")

    assert enqueued.replayed is False
    assert enqueued.envelope is not None
    assert (layout.root / f"requests/{enqueued.job_id}/job.json").is_file()
    assert (layout.root / f"requests/{enqueued.job_id}/spec.json").is_file()
    assert (layout.root / f"requests/{enqueued.job_id}/status.json").is_file()
    assert queue.result(enqueued.job_id) is None
    assert queue.status(enqueued.job_id).state == "queued"
    assert queue.status(enqueued.job_id).attempts == 0


def test_run_publishes_mock_result_and_final_status(layout, add_spec) -> None:
    queue = _queue(layout)
    enqueued = queue.enqueue(add_spec, approved=True, backend="mock")
    result = queue.run(enqueued.job_id)

    assert result.state == "mock_only"
    assert result.validation_level == "NONE"
    assert queue.status(enqueued.job_id).state == "mock_only"
    assert queue.status(enqueued.job_id).attempts == 1
    log_lines = layout.log_path(enqueued.job_id).read_text(encoding="utf-8").splitlines()
    events = [json.loads(line)["event"] for line in log_lines]
    assert "job_enqueued" in events
    assert "job_started" in events
    assert "job_finished" in events


def test_duplicate_content_is_idempotent_without_duplicate_writes(layout, add_spec) -> None:
    queue = _queue(layout)
    first = queue.submit(add_spec, approved=True, backend="mock")
    first_bytes = layout.result_path(first.job_id).read_bytes()
    first_spec_bytes = layout.spec_path(first.job_id).read_bytes()

    second = queue.submit(add_spec, approved=True, backend="mock")

    assert second == first
    assert len(list((layout.root / "requests").iterdir())) == 1
    assert len(list((layout.root / "results").iterdir())) == 1
    assert len(list((layout.root / "index").iterdir())) == 1
    assert layout.result_path(first.job_id).read_bytes() == first_bytes
    assert layout.spec_path(first.job_id).read_bytes() == first_spec_bytes


def test_duplicate_explicit_job_id_is_idempotent(layout, add_spec) -> None:
    queue = _queue(layout)
    first = queue.submit(
        add_spec, approved=True, job_id=FIXED_JOB_ID, backend="mock"
    )
    second = queue.submit(
        add_spec, approved=True, job_id=FIXED_JOB_ID, backend="mock"
    )
    assert first.job_id == second.job_id == FIXED_JOB_ID
    assert first == second


def test_same_job_id_with_different_spec_is_a_conflict(layout, add_spec) -> None:
    queue = _queue(layout)
    first = queue.submit(
        add_spec, approved=True, job_id=FIXED_JOB_ID, backend="mock"
    )
    original_spec = layout.spec_path(first.job_id).read_bytes()

    changed = copy.deepcopy(add_spec)
    changed["vi"]["description"] = "different content under the same ID"
    conflicted = queue.submit(
        changed, approved=True, job_id=FIXED_JOB_ID, backend="mock"
    )

    assert conflicted.state == "blocked"
    assert "JOB_CONFLICT" in " | ".join(conflicted.diagnostics)
    assert layout.spec_path(first.job_id).read_bytes() == original_spec


def test_invalid_job_id_is_rejected_before_any_write(layout, add_spec) -> None:
    queue = _queue(layout)
    result = queue.submit(
        add_spec, approved=True, job_id="../../escape", backend="mock"
    )
    assert result.state == "blocked"
    assert "INVALID_JOB_ID" in " | ".join(result.diagnostics)
    assert not (layout.root / "requests").exists()


def test_retry_with_a_new_explicit_job_id_is_allowed(layout, add_spec) -> None:
    failing = _queue(layout, MockOptions(simulate="fail"))
    failed = failing.submit(
        add_spec, approved=True, job_id=FIXED_JOB_ID, backend="mock"
    )
    assert failed.state == "failed"

    healthy = _queue(layout)
    retried = healthy.submit(
        add_spec, approved=True, job_id=SECOND_JOB_ID, backend="mock"
    )
    assert retried.job_id == SECOND_JOB_ID
    assert retried.state == "mock_only"
    assert (layout.root / f"requests/{FIXED_JOB_ID}/job.json").is_file()
    assert (layout.root / f"requests/{SECOND_JOB_ID}/job.json").is_file()


def test_timeout_fails_and_discards_the_adapter_result(layout, add_spec) -> None:
    queue = _queue(layout, MockOptions(delay_seconds=0.2))
    started = time.monotonic()
    result = queue.submit(
        add_spec, approved=True, backend="mock", timeout_seconds=0.05
    )
    elapsed = time.monotonic() - started

    assert result.state == "failed"
    assert result.validation_level == "NONE"
    assert result.artifacts == ()
    assert "BUILD_TIMEOUT" in " | ".join(result.diagnostics)
    assert result.duration_seconds >= 0.05
    assert elapsed < 2.0
    assert list(layout.root.rglob("*.vi")) == []


def test_adapter_exception_becomes_a_bounded_failure(layout, add_spec) -> None:
    queue = _queue(layout, MockOptions(simulate="error"))
    result = queue.submit(add_spec, approved=True, backend="mock")

    assert result.state == "failed"
    assert result.validation_level == "NONE"
    assert result.error_code == "BUILD_INTERNAL_ERROR"
    assert all("\n" not in diagnostic for diagnostic in result.diagnostics)
    assert "Traceback" not in " | ".join(result.diagnostics)


def test_live_lease_prevents_double_execution(layout, add_spec) -> None:
    queue = _queue(layout)
    enqueued = queue.enqueue(add_spec, approved=True, backend="mock")
    layout.write_json(
        f"requests/{enqueued.job_id}/.lease",
        {
            "job_id": enqueued.job_id,
            "token": "held-by-test",
            "pid": 1,
            "created_at": "2026-01-01T00:00:00Z",
            "expires_at": time.time() + 600,
        },
        replace=False,
    )

    with pytest.raises(JobInProgressError):
        queue.run(enqueued.job_id)
    assert queue.result(enqueued.job_id) is None


class _BlockingMockAdapter:
    """Mock adapter that holds the job open until the test releases it."""

    name = "mock"
    produces_native_artifacts = False

    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def available(self):
        return True, ()

    def build(self, context, *, timeout_seconds):
        self.started.set()
        if not self.release.wait(timeout=5.0):
            raise RuntimeError("test adapter was not released")
        return AdapterResult(
            state="mock_only",
            validation_level="NONE",
            diagnostics=("MOCK_ONLY: blocking test adapter; no VI was produced.",),
        )


def _start_run(queue: JobQueue, job_id: str) -> tuple[threading.Thread, dict]:
    outcome: dict = {}

    def target() -> None:
        try:
            outcome["result"] = queue.run(job_id)
        except BaseException as exc:  # surfaced to the test thread
            outcome["error"] = exc

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    return thread, outcome


def _wait_for_live_lease(layout: WorkspaceLayout, job_id: str, fake_clock) -> dict:
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        lease = layout.read_json(f"requests/{job_id}/.lease", max_bytes=8 * 1024)
        if isinstance(lease, dict) and float(lease.get("expires_at", 0)) > fake_clock.wall_time():
            return lease
        time.sleep(0.01)
    raise AssertionError("lease was not renewed before the simulated expiry")


def test_lease_outlives_the_default_ttl_for_a_long_timeout(
    layout, add_spec, fake_clock
) -> None:
    adapter = _BlockingMockAdapter()
    queue = JobQueue(layout, adapter, clock=fake_clock)
    enqueued = queue.enqueue(
        add_spec, approved=True, backend="mock", timeout_seconds=600
    )

    thread, outcome = _start_run(queue, enqueued.job_id)
    try:
        assert adapter.started.wait(2.0)
        lease = layout.read_json(f"requests/{enqueued.job_id}/.lease", max_bytes=8 * 1024)
        # The lease must cover the full 600 s timeout plus grace, not the 300 s
        # baseline TTL.
        assert lease["expires_at"] >= fake_clock.wall_time() + 600 + LEASE_GRACE_SECONDS

        # Simulate the job still running after 300 s of wall-clock time.
        fake_clock.advance(350)
        assert layout.read_json(f"requests/{enqueued.job_id}/.lease")["expires_at"] > (
            fake_clock.wall_time()
        )

        # A concurrent builder must not be able to start the same job.
        other_queue = JobQueue(layout, MockBuilderAdapter(), clock=fake_clock)
        with pytest.raises(JobInProgressError):
            other_queue.run(enqueued.job_id)
        assert other_queue.recover() == ()
    finally:
        adapter.release.set()
        thread.join(5.0)

    assert "error" not in outcome, outcome.get("error")
    assert outcome["result"].state == "mock_only"


def test_lease_is_renewed_while_a_runaway_adapter_is_still_running(
    layout, add_spec, fake_clock
) -> None:
    adapter = _BlockingMockAdapter()
    queue = JobQueue(
        layout,
        adapter,
        clock=fake_clock,
        lease_renew_interval_seconds=0.01,
    )
    enqueued = queue.enqueue(
        add_spec, approved=True, backend="mock", timeout_seconds=600
    )

    thread, outcome = _start_run(queue, enqueued.job_id)
    try:
        assert adapter.started.wait(2.0)
        # Move past the initial timeout+grace expiry.  Only renewal can keep
        # this lease live.
        fake_clock.advance(700)
        lease = _wait_for_live_lease(layout, enqueued.job_id, fake_clock)
        assert lease["renewed_at"]
        assert lease["expires_at"] > fake_clock.wall_time()

        other_queue = JobQueue(layout, MockBuilderAdapter(), clock=fake_clock)
        with pytest.raises(JobInProgressError):
            other_queue.run(enqueued.job_id)
        assert other_queue.recover() == ()
    finally:
        adapter.release.set()
        thread.join(5.0)

    # The simulated elapsed time exceeds the job deadline, so the queue must
    # honestly fail it even though the lease was renewed.
    assert "error" not in outcome, outcome.get("error")
    result = outcome["result"]
    assert result.state == "failed"
    assert result.error_code == "BUILD_TIMEOUT"
    assert "BUILD_TIMEOUT" in " | ".join(result.diagnostics)


def test_recovery_after_lease_expiration(layout, add_spec, fake_clock) -> None:
    queue = JobQueue(layout, MockBuilderAdapter(), clock=fake_clock)
    enqueued = queue.enqueue(
        add_spec, approved=True, backend="mock", timeout_seconds=600
    )
    layout.write_json(
        f"requests/{enqueued.job_id}/.lease",
        {
            "job_id": enqueued.job_id,
            "token": "crashed-builder",
            "pid": 99,
            "created_at": "2026-01-01T00:00:00Z",
            "expires_at": fake_clock.wall_time() + 600 + LEASE_GRACE_SECONDS,
        },
        replace=False,
    )

    fake_clock.advance(600 + LEASE_GRACE_SECONDS + 1)
    recovered = queue.recover()
    assert len(recovered) == 1
    result = recovered[0]
    assert result.state == "failed"
    assert result.error_code == "INTERRUPTED_BEFORE_BUILD"
    assert "was not silently re-run" in " | ".join(result.diagnostics)


def test_recovery_records_orphaned_queued_job(layout, add_spec) -> None:
    queue = _queue(layout)
    enqueued = queue.enqueue(add_spec, approved=True, backend="mock")

    recovered = queue.recover()
    assert len(recovered) == 1
    result = recovered[0]
    assert result.job_id == enqueued.job_id
    assert result.state == "failed"
    assert result.error_code == "INTERRUPTED_BEFORE_BUILD"
    assert "was not silently re-run" in " | ".join(result.diagnostics)
    assert queue.result(enqueued.job_id) == result

    # Recovery is idempotent once a result exists.
    again = queue.recover()
    assert len(again) == 1
    assert again[0] == result


def test_recovery_quarantines_partial_build_artifacts(layout, add_spec) -> None:
    queue = _queue(layout)
    enqueued = queue.enqueue(add_spec, approved=True, backend="mock")
    layout.write_bytes(f"staging/{enqueued.job_id}/partial.vi", b"NOT A REAL VI")
    layout.write_bytes(
        f"generated/{enqueued.job_id}/Add_Two_Numbers.vi", b"NOT A REAL VI"
    )
    layout.write_json(
        f"requests/{enqueued.job_id}/.lease",
        {
            "job_id": enqueued.job_id,
            "token": "crashed-builder",
            "pid": 2,
            "created_at": "2026-01-01T00:00:00Z",
            "expires_at": 0.0,
        },
        replace=False,
    )

    recovered = queue.recover()
    assert len(recovered) == 1
    result = recovered[0]
    assert result.state == "failed"
    assert result.error_code == "RECOVERED_INCOMPLETE_BUILD"
    assert result.artifacts == ()
    assert not (layout.root / f"staging/{enqueued.job_id}").exists()
    assert not (layout.root / f"generated/{enqueued.job_id}").exists()
    quarantine = layout.root / "quarantine" / enqueued.job_id
    assert quarantine.is_dir()
    assert list(quarantine.rglob("*.vi"))
    assert not any(
        path.is_file()
        for path in (layout.root / "generated").rglob("*.vi")
    )


def test_recovery_leaves_live_lease_alone(layout, add_spec) -> None:
    queue = _queue(layout)
    enqueued = queue.enqueue(add_spec, approved=True, backend="mock")
    layout.write_json(
        f"requests/{enqueued.job_id}/.lease",
        {
            "job_id": enqueued.job_id,
            "token": "live",
            "pid": 3,
            "created_at": "2026-01-01T00:00:00Z",
            "expires_at": time.time() + 600,
        },
        replace=False,
    )

    assert queue.recover() == ()
    assert queue.result(enqueued.job_id) is None
    assert queue.status(enqueued.job_id).state == "queued"


def test_recovery_handles_invalid_manifest(layout, add_spec) -> None:
    queue = _queue(layout)
    enqueued = queue.enqueue(add_spec, approved=True, backend="mock")
    layout.write_bytes(f"requests/{enqueued.job_id}/job.json", b"{not valid json", replace=True)

    recovered = queue.recover()
    assert len(recovered) == 1
    result = recovered[0]
    assert result.state == "failed"
    assert result.error_code == "INVALID_JOB_MANIFEST"
    assert "INVALID_JOB_MANIFEST" in " | ".join(result.diagnostics)


def test_status_unknown_job_is_explicit(layout) -> None:
    queue = _queue(layout)
    with pytest.raises(JobNotFoundError):
        queue.status(new_job_id())


def test_status_is_reported_before_and_after_run(layout, add_spec) -> None:
    queue = _queue(layout)
    enqueued = queue.enqueue(add_spec, approved=True, backend="mock")
    assert queue.status(enqueued.job_id).state == "queued"

    queue.run(enqueued.job_id)
    status = queue.status(enqueued.job_id)
    assert status.state == "mock_only"
    assert status.is_final
    assert status.attempts == 1
    assert status.diagnostics


def test_running_an_already_finished_job_is_idempotent(layout, add_spec) -> None:
    queue = _queue(layout)
    result = queue.submit(add_spec, approved=True, backend="mock")
    again = queue.run(result.job_id)
    assert again == result
    assert len(list((layout.root / "results").iterdir())) == 1


class _CrashingPartialAdapter:
    name = "mock"
    produces_native_artifacts = False

    def available(self):
        return True, ()

    def build(self, context, *, timeout_seconds):
        context.layout.write_bytes(
            f"generated/{context.job_id}/partial.vi", b"NOT A REAL VI"
        )
        raise RuntimeError("simulated crash after writing partial output")


def test_adapter_crash_quarantines_partial_artifacts(layout, add_spec) -> None:
    queue = JobQueue(layout, _CrashingPartialAdapter())
    result = queue.submit(add_spec, approved=True, backend="mock")

    assert result.state == "failed"
    assert result.artifacts == ()
    assert not (layout.root / f"generated/{result.job_id}").exists()
    quarantine = layout.root / "quarantine" / result.job_id
    assert list(quarantine.rglob("*.vi"))
    assert not any((layout.root / "generated").rglob("*.vi"))


class _AvailableNativeAdapter:
    name = "native"
    produces_native_artifacts = True

    def available(self):
        return True, ()

    def build(self, context, *, timeout_seconds):
        raise AssertionError("native builder must not run in this test")


def test_available_native_adapter_still_rejects_unverified_nodes(
    layout, add_spec
) -> None:
    queue = JobQueue(layout, _AvailableNativeAdapter())
    result = queue.submit(add_spec, approved=True, backend="native")

    assert result.state == "blocked"
    assert "NATIVE_NODE_NOT_VERIFIED" in " | ".join(result.diagnostics)
    assert not (layout.root / "requests").exists()


def test_recovery_quarantines_corrupt_result(layout, add_spec) -> None:
    queue = _queue(layout)
    enqueued = queue.enqueue(add_spec, approved=True, backend="mock")
    layout.write_bytes(
        f"results/{enqueued.job_id}/result.json", b"{corrupt result", replace=True
    )

    recovered = queue.recover()
    assert len(recovered) == 1
    result = recovered[0]
    assert result.state == "failed"
    assert result.error_code == "CORRUPT_RESULT_QUARANTINED"
    assert "CORRUPT_RESULT" in " | ".join(result.diagnostics)
    assert (layout.root / f"results/{enqueued.job_id}/result.json").is_file()
    assert list((layout.root / "quarantine" / enqueued.job_id).rglob("result.json"))
