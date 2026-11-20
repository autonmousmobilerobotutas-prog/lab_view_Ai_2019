"""Application bootstrap: argument parsing, error boundary, event loop.

Usage::

    python -m labview_ai.ui             # interactive window
    python -m labview_ai.ui --smoke     # start, render, print proof line, exit 0
    python -m labview_ai.ui --skip-probe  # skip the loopback Ollama refresh

``--smoke`` performs no network I/O, which keeps headless evidence deterministic.
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import sys
import time
import traceback
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory

from labview_ai import __version__


def _install_excepthook(*, show_dialog: bool) -> None:
    """Log every unhandled exception; optionally show it in a dialog too."""

    def _hook(exc_type: type[BaseException], exc: BaseException, tb: object) -> None:
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        print("Unhandled exception in LabVIEW AI Copilot UI:\n" + text, file=sys.stderr)
        if not show_dialog:
            return
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox

            if QApplication.instance() is not None:
                QMessageBox.critical(
                    None,
                    "Unexpected error",
                    f"{exc_type.__name__}: {exc}\n\nFull details were written to stderr.",
                )
        except Exception:  # noqa: BLE001 - never raise from the error boundary
            pass

    sys.excepthook = _hook


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m labview_ai.ui",
        description=(
            "LabVIEW AI Copilot 2019 desktop companion (planning + mock build status; "
            "native VI generation is Windows-only and unverified)."
        ),
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="start the window, render briefly, print a proof line and exit 0",
    )
    parser.add_argument(
        "--skip-probe",
        action="store_true",
        help="do not probe the local Ollama endpoint on startup",
    )
    parser.add_argument(
        "--verify-workspace",
        type=Path,
        metavar="OUTPUT_DIR",
        help="run an offline packaged workspace check and save screenshots",
    )
    parser.add_argument(
        "--verify-cad",
        type=Path,
        metavar="MODEL",
        help="check a specific approved local model with --verify-workspace",
    )
    parser.add_argument(
        "--verify-step",
        action="store_true",
        help="require the STEP converter during workspace verification",
    )
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def run(argv: Sequence[str] | None = None) -> int:
    multiprocessing.freeze_support()
    raw = list(sys.argv if argv is None else argv)
    args, qt_args = _build_parser().parse_known_args(raw[1:])

    from platformdirs import user_data_path
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from labview_ai.workspace import SessionStore

    app = QApplication([raw[0], *qt_args])
    app.setApplicationName("Robot Engineering Assistant")
    app.setOrganizationName("RobotEngineeringAssistant")
    app.setApplicationVersion(__version__)

    offscreen = os.environ.get("QT_QPA_PLATFORM", "") == "offscreen"
    _install_excepthook(show_dialog=not (args.smoke or args.verify_workspace or offscreen))

    from labview_ai.ui.main_window import MainWindow

    if args.verify_workspace:
        from labview_ai.ui.release_smoke import verify_workspace

        with TemporaryDirectory(prefix="robot-release-check-") as temporary:
            test_dir = Path(temporary)
            window = MainWindow(
                probe_on_start=False,
                session_store=SessionStore(test_dir / "sessions.sqlite3"),
                settings=QSettings(str(test_dir / "settings.ini"), QSettings.Format.IniFormat),
            )
            return verify_workspace(
                app, window, args.verify_workspace, args.verify_cad, verify_step=args.verify_step
            )

    probe_on_start = not (args.skip_probe or args.smoke)
    data_dir = user_data_path("RobotEngineeringAssistant", appauthor=False)
    store = SessionStore(data_dir / "sessions.sqlite3")
    settings = QSettings("RobotEngineeringAssistant", "RobotEngineeringAssistant")
    window = MainWindow(
        probe_on_start=probe_on_start,
        session_store=store,
        settings=settings,
    )
    if settings.value("planner", "offline") == "ollama":
        model = str(settings.value("model", "")).strip()
        if model:
            window.configure_planner("ollama", model)
    window.show()

    if args.smoke:
        deadline = time.monotonic() + 0.6
        while time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        print("SMOKE_OK " + window.smoke_summary())
        window.close()
        app.processEvents()
        window.deleteLater()
        app.processEvents()
        return 0

    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(run())
