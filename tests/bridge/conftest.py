"""Shared fixtures for the bridge test suite (no NI/LabVIEW dependencies)."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

import pytest

from labview_ai.bridge.mock_adapter import MockBuilderAdapter
from labview_ai.bridge.paths import WorkspaceLayout
from labview_ai.bridge.queue import JobQueue

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def add_spec() -> dict[str, Any]:
    return json.loads((ROOT / "examples/add-two-numbers.v1.json").read_text(encoding="utf-8"))


@pytest.fixture
def spec_factory(add_spec):
    def make() -> dict[str, Any]:
        return copy.deepcopy(add_spec)

    return make


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    return tmp_path / "workspace"


@pytest.fixture
def layout(workspace: Path) -> WorkspaceLayout:
    return WorkspaceLayout(workspace)


@pytest.fixture
def queue(layout: WorkspaceLayout) -> JobQueue:
    return JobQueue(layout, MockBuilderAdapter())


class FakeClock:
    def __init__(self, start: float = 1_000.0) -> None:
        self.value = start

    def now_iso(self) -> str:
        return "2026-01-01T00:00:00.000Z"

    def monotonic(self) -> float:
        return self.value

    def wall_time(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += seconds


@pytest.fixture
def fake_clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def make_symlink():
    """Skip only when this Windows account cannot create symlinks."""
    def create(target, link):
        try:
            os.symlink(target, link, target_is_directory=Path(target).is_dir())
        except OSError as exc:
            if os.name == "nt" and exc.winerror == 1314:
                pytest.skip("Windows symlink privilege unavailable; run in symlink-enabled CI")
            raise
    return create
