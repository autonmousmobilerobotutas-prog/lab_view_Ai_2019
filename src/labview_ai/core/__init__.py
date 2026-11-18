"""Offline-first PlannerPort factory.

The default implementation is a deterministic, scope-limited Add VI planner.
It is not model-backed and does not create native LabVIEW files.
"""
from __future__ import annotations

from .planner import OfflinePlanner


def create_planner() -> OfflinePlanner:
    """Provide the UI with the real core implementation, not its demo fallback."""
    return OfflinePlanner()


__all__ = ["OfflinePlanner", "create_planner"]
