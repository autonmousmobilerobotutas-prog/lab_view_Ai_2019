"""Small Qt helpers for tests written without pytest-qt."""
from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtWidgets import QApplication, QListWidget


def process_events(seconds: float = 0.0) -> None:
    """Pump the event loop for a fixed duration."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    QApplication.processEvents()


def wait_until(predicate: Callable[[], bool], timeout: float = 5.0) -> bool:
    """Pump events until *predicate* is true or the timeout expires."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    QApplication.processEvents()
    return bool(predicate())


def list_text(widget: QListWidget) -> str:
    """All rows of a QListWidget joined with newlines."""
    return "\n".join(widget.item(row).text() for row in range(widget.count()))


def transcript_text(window) -> str:
    """Every transcript row of the given MainWindow."""
    return list_text(window.chat_panel.transcript)
