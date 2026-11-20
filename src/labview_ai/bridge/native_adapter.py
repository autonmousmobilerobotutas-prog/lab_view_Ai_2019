"""Fail-closed placeholder for the Windows LabVIEW 2019 native dispatcher.

This module exists so the rest of the bridge has a real backend boundary, not a
pretend one.  On this Omarchy/Linux worktree the native backend is always
unavailable.  Even on Windows it stays blocked until:

1. a genuine LabVIEW 2019 installation has produced the M0 evidence file,
2. the evidence verifies as M0-passed with a real generated VI hash, and
3. an explicit native runner is wired in after that proof.

No LabVIEW process, COM call, subprocess or VI binary is created here.
"""
from __future__ import annotations

import json
import math
import os
import platform
import re
from dataclasses import dataclass
from hashlib import file_digest
from pathlib import Path
from typing import Protocol

from .adapter import AdapterResult, JobContext
from .errors import BuildTimeoutError
from .spec import SpecValidation
from .util import truncate

EVIDENCE_ENV = "LABVIEW_AI_M0_EVIDENCE"
DISPATCHER_ENV = "LABVIEW_AI_NATIVE_DISPATCHER"
EVIDENCE_SCHEMA = "labview-ai-m0-evidence/v1"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
MAX_EVIDENCE_BYTES = 64 * 1024
MAX_M0_VI_BYTES = 16 * 1024 * 1024
M0_ARTIFACT = "Add_Two_Numbers.vi"


class NativeRunner(Protocol):
    """Only to be implemented after the M0 evidence has been reviewed."""

    def __call__(
        self, context: JobContext, *, timeout_seconds: float
    ) -> AdapterResult: ...


@dataclass(frozen=True, slots=True)
class NativeEvidence:
    labview_year: int
    bitness: int
    version: str
    generated_vi_sha256: str
    functional_test_count: int
    reviewer: str
    recorded_at: str


@dataclass(frozen=True, slots=True)
class NativeReadiness:
    available: bool
    diagnostics: tuple[str, ...]
    evidence: NativeEvidence | None = None


def native_add_supported(validation: SpecValidation) -> bool:
    """Check the planned M0 graph subset. Readiness is a separate requirement."""
    spec = validation.spec
    if not validation.ok or validation.target != "host" or spec is None:
        return False
    return (
        validation.node_keys == ("numeric.add",)
        and sorted((pin["name"], pin["data_type"]) for pin in spec["controls"])
        == [("A", "DBL"), ("B", "DBL")]
        and len(spec["indicators"]) == 1
        and spec["indicators"][0]["name"] in {"Result", "Sum"}
        and spec["indicators"][0]["data_type"] == "DBL"
        and len(spec["connections"]) == 3
    )


def _load_evidence(path: Path | None) -> tuple[NativeEvidence | None, tuple[str, ...]]:
    if path is None:
        return None, (
            f"NATIVE_EVIDENCE_MISSING: set {EVIDENCE_ENV} to a reviewed M0 evidence "
            "JSON file outside the public Git tree",
        )
    try:
        resolved = path.expanduser().resolve(strict=True)
    except (OSError, RuntimeError):
        return None, (
            "NATIVE_EVIDENCE_MISSING: the configured M0 evidence file does not exist",
        )
    if not resolved.is_file():
        return None, ("NATIVE_EVIDENCE_MISSING: the M0 evidence path is not a file",)
    try:
        if resolved.stat().st_size > MAX_EVIDENCE_BYTES:
            return None, ("NATIVE_EVIDENCE_INVALID: evidence file is too large",)
        data = json.loads(resolved.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, (f"NATIVE_EVIDENCE_INVALID: {truncate(str(exc), 200)}",)
    if not isinstance(data, dict):
        return None, ("NATIVE_EVIDENCE_INVALID: evidence must be a JSON object",)
    if data.get("schema") != EVIDENCE_SCHEMA:
        return None, (
            f"NATIVE_EVIDENCE_INVALID: schema must be '{EVIDENCE_SCHEMA}'",
        )
    if data.get("m0_passed") is not True:
        return None, (
            "NATIVE_EVIDENCE_NOT_PASSED: m0_passed is not true; native generation "
            "remains blocked",
        )
    labview = data.get("labview")
    if not isinstance(labview, dict):
        return None, ("NATIVE_EVIDENCE_INVALID: missing labview object",)
    year = labview.get("year")
    bitness = labview.get("bitness")
    version = labview.get("version")
    scripting = labview.get("vi_scripting_enabled")
    if year != 2019:
        return None, ("NATIVE_EVIDENCE_INVALID: labview.year must be 2019",)
    if type(bitness) is not int or bitness != 32:
        return None, ("NATIVE_EVIDENCE_INVALID: labview.bitness must be 32 for this milestone",)
    if not isinstance(version, str) or not version:
        return None, ("NATIVE_EVIDENCE_INVALID: labview.version is required",)
    if scripting is not True:
        return None, (
            "NATIVE_EVIDENCE_INVALID: labview.vi_scripting_enabled is not true",
        )
    if labview.get("development_license_usable") is not True:
        return None, ("NATIVE_LICENSE_UNVERIFIED: development license evidence is required",)
    if data.get("reopened_in_labview") is not True:
        return None, ("NATIVE_REOPEN_UNVERIFIED: reopen the saved VI in LabVIEW 2019",)
    generated_hash = data.get("generated_vi_sha256")
    if not isinstance(generated_hash, str) or not _SHA256.fullmatch(generated_hash):
        return None, (
            "NATIVE_EVIDENCE_INVALID: generated_vi_sha256 must be 64 lowercase hex",
        )
    tests = data.get("functional_tests")
    if not isinstance(tests, list) or not tests:
        return None, (
            "NATIVE_EVIDENCE_INVALID: functional_tests must be a non-empty list",
        )
    for index, test in enumerate(tests):
        if not isinstance(test, dict):
            return None, (
                f"NATIVE_EVIDENCE_INVALID: functional_tests[{index}] must be an object",
            )
        observed = test.get("observed")
        expected = test.get("expected")
        if (
            isinstance(observed, bool)
            or isinstance(expected, bool)
            or not isinstance(observed, (int, float))
            or not isinstance(expected, (int, float))
            or not math.isfinite(float(observed))
            or not math.isfinite(float(expected))
            or float(observed) != float(expected)
            or test.get("passed") is not True
        ):
            return None, (
                f"NATIVE_EVIDENCE_INVALID: functional_tests[{index}] is not a "
                "passed case with observed == expected",
            )
    reviewer = data.get("reviewer")
    recorded_at = data.get("recorded_at")
    if not isinstance(reviewer, str) or not reviewer.strip():
        return None, ("NATIVE_EVIDENCE_INVALID: reviewer is required",)
    if not isinstance(recorded_at, str) or not recorded_at.strip():
        return None, ("NATIVE_EVIDENCE_INVALID: recorded_at is required",)
    for case, result in (("2 + 3", 5), ("-1 + 0", -1)):
        if not any(test.get("case") == case and test["observed"] == result for test in tests):
            return None, (f"NATIVE_FUNCTIONAL_TEST_MISSING: record the {case} = {result} case",)
    artifact = resolved.with_name(M0_ARTIFACT)
    try:
        if artifact.resolve(strict=True) != artifact or not artifact.is_file():
            raise OSError
        if artifact.stat().st_size > MAX_M0_VI_BYTES:
            return None, ("NATIVE_ARTIFACT_INVALID: the M0 VI exceeds the size limit",)
        with artifact.open("rb") as stream:
            if stream.read(4) != b"RSRC":
                return None, (
                    "NATIVE_ARTIFACT_INVALID: the saved file is not a VI resource",
                )
            stream.seek(0)
            actual = file_digest(stream, "sha256").hexdigest()
    except (OSError, RuntimeError):
        return None, ("NATIVE_ARTIFACT_MISSING: keep the saved VI beside the M0 evidence",)
    if actual != generated_hash:
        return None, ("NATIVE_ARTIFACT_HASH_MISMATCH: the saved VI differs from the reviewed hash",)
    return (
        NativeEvidence(
            labview_year=2019,
            bitness=int(bitness),
            version=version,
            generated_vi_sha256=generated_hash,
            functional_test_count=len(tests),
            reviewer=reviewer.strip()[:120],
            recorded_at=recorded_at.strip()[:64],
        ),
        (),
    )


class NativeDispatcherAdapter:
    name = "native"
    produces_native_artifacts = True

    def __init__(
        self,
        *,
        evidence_path: str | Path | None = None,
        dispatcher_path: str | Path | None = None,
        platform_name: str | None = None,
        runner: NativeRunner | None = None,
    ) -> None:
        if evidence_path is None:
            evidence_path = os.environ.get(EVIDENCE_ENV) or None
        if dispatcher_path is None:
            dispatcher_path = os.environ.get(DISPATCHER_ENV) or None
        self.evidence_path = Path(evidence_path) if evidence_path else None
        self.dispatcher_path = Path(dispatcher_path) if dispatcher_path else None
        self.platform_name = platform_name or platform.system()
        self.runner = runner

    def readiness(self) -> NativeReadiness:
        diagnostics: list[str] = []
        if self.platform_name != "Windows":
            diagnostics.append(
                "NATIVE_BUILDER_UNAVAILABLE: the LabVIEW 2019 VI Scripting builder "
                f"is Windows-only; this host reports '{self.platform_name}'"
            )
        evidence, evidence_diagnostics = _load_evidence(self.evidence_path)
        diagnostics.extend(evidence_diagnostics)
        if self.dispatcher_path is None:
            diagnostics.append(
                f"NATIVE_DISPATCHER_MISSING: set {DISPATCHER_ENV} to the reviewed "
                "Windows dispatcher location"
            )
        else:
            try:
                dispatcher_exists = self.dispatcher_path.expanduser().resolve(
                    strict=True
                ).is_file()
            except (OSError, RuntimeError):
                dispatcher_exists = False
            if not dispatcher_exists:
                diagnostics.append(
                    "NATIVE_DISPATCHER_MISSING: the configured dispatcher does not exist"
                )
        if self.runner is None:
            diagnostics.append(
                "NATIVE_RUNNER_NOT_IMPLEMENTED: bridge 0.1.0 intentionally has no "
                "native runner; implement it only after M0 passes on Windows"
            )
        available = (
            self.platform_name == "Windows"
            and evidence is not None
            and self.dispatcher_path is not None
            and not any(item.startswith("NATIVE_DISPATCHER_MISSING") for item in diagnostics)
            and self.runner is not None
        )
        return NativeReadiness(
            available=available,
            diagnostics=tuple(diagnostics),
            evidence=evidence,
        )

    def available(self) -> tuple[bool, tuple[str, ...]]:
        readiness = self.readiness()
        return readiness.available, readiness.diagnostics

    def build(self, context: JobContext, *, timeout_seconds: float) -> AdapterResult:
        readiness = self.readiness()
        context.log.event(
            "native_build_refused",
            job_id=context.job_id,
            available=readiness.available,
            diagnostics=list(readiness.diagnostics),
        )
        if not readiness.available or self.runner is None:
            return AdapterResult(
                state="blocked",
                validation_level="NONE",
                diagnostics=(
                    "NATIVE_BUILD_BLOCKED: the native LabVIEW 2019 builder is not "
                    "available or not verified on this machine.",
                    *readiness.diagnostics,
                    "NATIVE_BUILD_NOT_STARTED: no LabVIEW process was started and "
                    "no .vi file was created.",
                ),
                error_code="NATIVE_BUILDER_NOT_VERIFIED",
                metadata={"native_builder_invoked": False},
            )
        try:
            return self.runner(context, timeout_seconds=timeout_seconds)
        except BuildTimeoutError:
            raise
        except Exception as exc:
            return AdapterResult(
                state="failed",
                validation_level="NONE",
                diagnostics=(
                    "NATIVE_RUNNER_ERROR: the native runner failed; inspect the job "
                    "log for bounded diagnostics.",
                    f"NATIVE_RUNNER_ERROR_TYPE: {type(exc).__name__}",
                ),
                error_code="NATIVE_RUNNER_ERROR",
                metadata={"native_builder_invoked": False},
            )
