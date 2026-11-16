"""Background workers so model/bridge calls never block the Qt main thread.

A :class:`FunctionJob` runs a blocking callable (``PlannerPort.plan``,
``BuilderPort.build``, a health probe) on a ``QThreadPool``. Results come back
through queued Qt signals.

Cancellation is cooperative: the flag is checked before and after the blocking
call. An already-running blocking call cannot be interrupted from here, so the
UI says "cancel requested — waiting for the in-flight call to return" and never
calls this an emergency stop.
"""
from __future__ import annotations

import threading
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, Signal


class WorkerSignals(QObject):
    """Queued results delivered on the GUI thread."""

    succeeded = Signal(object)  # payload: whatever the callable returned
    failed = Signal(str, str)  # (summary, traceback/details)
    cancelled = Signal()


class FunctionJob(QRunnable):
    """Run ``fn()`` off the GUI thread with success/error/cancel signalling."""

    def __init__(self, fn: Callable[[], Any], *, label: str = "request") -> None:
        super().__init__()
        self.signals = WorkerSignals()
        self._fn = fn
        self._label = label
        self._cancel = threading.Event()
        self.setAutoDelete(True)

    # --- cancellation -------------------------------------------------------
    def cancel(self) -> None:
        """Ask the job to stop. Safe to call from the GUI thread at any time."""
        self._cancel.set()

    @property
    def cancel_requested(self) -> bool:
        return self._cancel.is_set()

    @property
    def label(self) -> str:
        return self._label

    # --- execution ----------------------------------------------------------
    def run(self) -> None:  # noqa: D401 - QRunnable entry point
        if self._cancel.is_set():
            self.signals.cancelled.emit()
            return
        try:
            result = self._fn()
        except Exception as exc:  # noqa: BLE001 - this is the error boundary
            if self._cancel.is_set():
                self.signals.cancelled.emit()
                return
            summary = f"{self._label} failed: {type(exc).__name__}: {exc}"
            details = "".join(
                traceback.format_exception(type(exc), exc, exc.__traceback__)
            )
            self.signals.failed.emit(summary, details)
            return
        if self._cancel.is_set():
            self.signals.cancelled.emit()
            return
        self.signals.succeeded.emit(result)
