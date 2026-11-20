"""Native backend gating tests. These do not invoke LabVIEW on any platform."""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from labview_ai.bridge.native_adapter import (
    EVIDENCE_SCHEMA,
    NativeDispatcherAdapter,
    native_add_supported,
)
from labview_ai.bridge.paths import WorkspaceLayout
from labview_ai.bridge.queue import JobQueue
from labview_ai.bridge.spec import validate_spec


def _evidence() -> dict:
    return {
        "schema": EVIDENCE_SCHEMA,
        "m0_passed": True,
        "labview": {
            "year": 2019,
            "bitness": 32,
            "version": "19.0f2",
            "vi_scripting_enabled": True,
            "development_license_usable": True,
        },
        "generated_vi_sha256": sha256(b"RSRC synthetic test fixture").hexdigest(),
        "reopened_in_labview": True,
        "functional_tests": [
            {"case": "2 + 3", "expected": 5.0, "observed": 5.0, "passed": True},
            {"case": "-1 + 0", "expected": -1.0, "observed": -1.0, "passed": True},
        ],
        "reviewer": "student-reviewer",
        "recorded_at": "2026-01-01T00:00:00Z",
    }


def _write_evidence(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "m0_evidence.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "Add_Two_Numbers.vi").write_bytes(b"RSRC synthetic test fixture")
    return path


def test_native_backend_is_unavailable_on_linux() -> None:
    adapter = NativeDispatcherAdapter(platform_name="Linux")
    available, diagnostics = adapter.available()
    assert available is False
    assert any("Windows-only" in item for item in diagnostics)
    assert any("NATIVE_RUNNER_NOT_IMPLEMENTED" in item for item in diagnostics)


def test_native_backend_requires_evidence_on_windows() -> None:
    adapter = NativeDispatcherAdapter(platform_name="Windows", evidence_path=None)
    available, diagnostics = adapter.available()
    assert available is False
    assert any("NATIVE_EVIDENCE_MISSING" in item for item in diagnostics)


def test_native_evidence_must_be_m0_passed(tmp_path: Path) -> None:
    data = _evidence()
    data["m0_passed"] = False
    adapter = NativeDispatcherAdapter(
        platform_name="Windows", evidence_path=_write_evidence(tmp_path, data)
    )
    available, diagnostics = adapter.available()
    assert available is False
    assert any("NATIVE_EVIDENCE_NOT_PASSED" in item for item in diagnostics)


def test_native_evidence_requires_labview_2019(tmp_path: Path) -> None:
    data = _evidence()
    data["labview"]["year"] = 2020
    adapter = NativeDispatcherAdapter(
        platform_name="Windows", evidence_path=_write_evidence(tmp_path, data)
    )
    available, diagnostics = adapter.available()
    assert available is False
    assert any("labview.year must be 2019" in item for item in diagnostics)


def test_native_evidence_requires_vi_scripting(tmp_path: Path) -> None:
    data = _evidence()
    data["labview"]["vi_scripting_enabled"] = False
    adapter = NativeDispatcherAdapter(
        platform_name="Windows", evidence_path=_write_evidence(tmp_path, data)
    )
    available, diagnostics = adapter.available()
    assert available is False
    assert any("vi_scripting_enabled is not true" in item for item in diagnostics)


def test_native_evidence_rejects_failed_functional_test(tmp_path: Path) -> None:
    data = _evidence()
    data["functional_tests"][0]["observed"] = 4.0
    adapter = NativeDispatcherAdapter(
        platform_name="Windows", evidence_path=_write_evidence(tmp_path, data)
    )
    available, diagnostics = adapter.available()
    assert available is False
    assert any("functional_tests[0]" in item for item in diagnostics)


def test_native_evidence_requires_both_m0_arithmetic_cases(tmp_path: Path) -> None:
    data = _evidence()
    negative = data["functional_tests"].pop()
    adapter = NativeDispatcherAdapter(
        platform_name="Windows", evidence_path=_write_evidence(tmp_path, data)
    )
    assert any("-1 + 0 = -1" in item for item in adapter.readiness().diagnostics)

    negative.update(expected=1, observed=1)
    data["functional_tests"].append(negative)
    _write_evidence(tmp_path, data)
    assert any("-1 + 0 = -1" in item for item in adapter.readiness().diagnostics)


def test_native_evidence_rejects_invalid_generated_hash(tmp_path: Path) -> None:
    data = _evidence()
    data["generated_vi_sha256"] = "not-a-hash"
    adapter = NativeDispatcherAdapter(
        platform_name="Windows", evidence_path=_write_evidence(tmp_path, data)
    )
    available, diagnostics = adapter.available()
    assert available is False
    assert any("generated_vi_sha256" in item for item in diagnostics)


def test_native_evidence_rejects_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "m0_evidence.json"
    path.write_text("{not json", encoding="utf-8")
    adapter = NativeDispatcherAdapter(platform_name="Windows", evidence_path=path)
    available, diagnostics = adapter.available()
    assert available is False
    assert any("NATIVE_EVIDENCE_INVALID" in item for item in diagnostics)


def test_valid_evidence_is_parsed_but_runner_is_still_blocked(tmp_path: Path) -> None:
    evidence_path = _write_evidence(tmp_path, _evidence())
    dispatcher = tmp_path / "Dispatcher.vi"
    dispatcher.write_bytes(b"placeholder path; no LabVIEW process is started")
    adapter = NativeDispatcherAdapter(
        platform_name="Windows",
        evidence_path=evidence_path,
        dispatcher_path=dispatcher,
    )
    readiness = adapter.readiness()
    assert readiness.evidence is not None
    assert readiness.evidence.labview_year == 2019
    assert readiness.evidence.bitness == 32
    assert readiness.evidence.functional_test_count == 2
    assert readiness.available is False
    assert any("NATIVE_RUNNER_NOT_IMPLEMENTED" in item for item in readiness.diagnostics)


def test_missing_license_evidence_blocks_native(tmp_path):
    data = _evidence()
    data["labview"]["development_license_usable"] = False
    adapter = NativeDispatcherAdapter(platform_name="Windows", evidence_path=_write_evidence(tmp_path, data))
    assert any("LICENSE" in item for item in adapter.readiness().diagnostics)


def test_wrong_bitness_blocks_native(tmp_path):
    data = _evidence()
    data["labview"]["bitness"] = 64
    adapter = NativeDispatcherAdapter(platform_name="Windows", evidence_path=_write_evidence(tmp_path, data))
    assert any("bitness must be 32" in item for item in adapter.readiness().diagnostics)


def test_reopen_and_artifact_hash_are_required(tmp_path):
    data = _evidence()
    data["reopened_in_labview"] = False
    adapter = NativeDispatcherAdapter(platform_name="Windows", evidence_path=_write_evidence(tmp_path, data))
    assert any("REOPEN" in item for item in adapter.readiness().diagnostics)
    data["reopened_in_labview"] = True
    _write_evidence(tmp_path, data)
    (tmp_path / "Add_Two_Numbers.vi").write_bytes(b"RSRC changed test artifact")
    assert any("HASH_MISMATCH" in item for item in adapter.readiness().diagnostics)
    fake = b'{"name":"Add_Two_Numbers"}'
    data["generated_vi_sha256"] = sha256(fake).hexdigest()
    _write_evidence(tmp_path, data)
    (tmp_path / "Add_Two_Numbers.vi").write_bytes(fake)
    assert any("ARTIFACT_INVALID" in item for item in adapter.readiness().diagnostics)


def test_queue_native_request_is_blocked_not_mocked(layout: WorkspaceLayout, add_spec) -> None:
    queue = JobQueue(layout, NativeDispatcherAdapter(platform_name="Linux"))
    result = queue.submit(add_spec, approved=True, backend="native")

    assert result.state == "blocked"
    assert result.validation_level == "NONE"
    assert result.artifacts == ()
    assert result.native_builder_invoked is False
    text = " | ".join(result.diagnostics)
    assert "NATIVE_BUILDER_UNAVAILABLE" in text
    assert not (layout.root / "results").exists()
    assert list(layout.root.rglob("*.vi")) == []


def test_native_add_preflight_recognizes_only_the_single_host_add(add_spec):
    assert native_add_supported(validate_spec(add_spec))
    add_spec["nodes"][0]["key"] = "hardware.arbitrary"
    assert not native_add_supported(validate_spec(add_spec))
    add_spec["nodes"][0]["key"] = "numeric.add"
    add_spec["controls"].append({"id": "c", "name": "C", "data_type": "DBL"})
    assert not native_add_supported(validate_spec(add_spec))
