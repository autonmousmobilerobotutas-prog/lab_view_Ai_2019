"""Main window: three-pane shell wiring the panels to injected ports.

Responsibilities:

- Instantiate with injected ``PlannerPort`` / ``BuilderPort`` (no NI imports).
- Run every potentially blocking port call on a ``QThreadPool`` worker.
- Enforce the approval gate: the builder is called only from the explicit
  approval action, with ``approved=True``, and never when a prompt is submitted.
- Show truthful plan/build/validation states and offline diagnostics.
"""
from __future__ import annotations

import platform
from datetime import datetime

from PySide6.QtCore import Qt, QThreadPool, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from labview_ai.contracts import (
    BuilderPort,
    BuildResult,
    GenerationRequest,
    PlannerPort,
    PlanResult,
)
from labview_ai.ui.build_panel import BuildPanel
from labview_ai.ui.chat_panel import ChatPanel
from labview_ai.ui.health import (
    HealthProbe,
    OllamaProbe,
    OllamaStatus,
    PlatformCapability,
    current_capability,
)
from labview_ai.ui.ports import LoadedPorts, load_ports
from labview_ai.ui.project_panel import ProjectPanel
from labview_ai.ui.states import CANCEL_EXPLANATION, describe_build, plan_status_short
from labview_ai.ui.workers import FunctionJob

TARGETS: tuple[tuple[str, str], ...] = (
    ("host", "My Computer (host)"),
    ("myrio_rt", "myRIO RT (myrio_rt)"),
)

SAFETY_FOOTER = (
    "Build-only. Generated code is never auto-deployed to physical motors. "
    "MOCK_ONLY reports contain no .vi file."
)


class MainWindow(QMainWindow):
    """Application shell for LabVIEW AI Copilot 2019."""

    def __init__(
        self,
        planner: PlannerPort | None = None,
        builder: BuilderPort | None = None,
        *,
        planner_source: str | None = None,
        builder_source: str | None = None,
        health_probe: HealthProbe | None = None,
        capability: PlatformCapability | None = None,
        probe_on_start: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if planner is None or builder is None:
            loaded: LoadedPorts = load_ports()
            planner = planner if planner is not None else loaded.planner
            builder = builder if builder is not None else loaded.builder
            planner_source = planner_source or loaded.planner_source
            builder_source = builder_source or loaded.builder_source

        self._planner = planner
        self._builder = builder
        self._planner_source = planner_source or "injected planner"
        self._builder_source = builder_source or "injected builder"
        self._probe: HealthProbe = health_probe or OllamaProbe()
        self._capability = capability or current_capability(platform.system())

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(4)
        self._jobs: dict[str, FunctionJob] = {}
        self._plan_cancelled = False

        self.setWindowTitle("LabVIEW AI Copilot 2019 — Desktop Companion (design build)")
        self.setMinimumSize(1100, 700)

        self._build_ui()
        self._connect_signals()
        self._apply_capability()

        if probe_on_start:
            QTimer.singleShot(0, self.refresh_status)

    # ------------------------------------------------------------------ UI ---
    def _build_ui(self) -> None:
        # Top bar -------------------------------------------------------------
        top = QWidget(self)
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(8, 6, 8, 6)
        top_layout.setSpacing(4)

        title = QLabel("LabVIEW AI Copilot 2019", top)
        title.setObjectName("app_title")
        font = title.font()
        font.setBold(True)
        font.setPointSize(font.pointSize() + 2)
        title.setFont(font)

        self.mode_label = QLabel("Mode: LOCAL-ONLY (no external network calls)", top)
        self.mode_label.setAccessibleName("Operating mode")

        self.ollama_label = QLabel("Ollama: not checked yet", top)
        self.ollama_label.setAccessibleName("Ollama status")

        self.ports_label = QLabel(
            f"Planner: {self._planner_source}  ·  Builder: {self._builder_source}", top
        )
        self.ports_label.setWordWrap(True)
        self.ports_label.setAccessibleName("Active port implementations")

        target_label = QLabel("Target:", top)
        self.target_combo = QComboBox(top)
        self.target_combo.setAccessibleName("Target selector")
        self.target_combo.setAccessibleDescription(
            "Choose My Computer (host) or myRIO RT (myrio_rt)."
        )
        for value, label in TARGETS:
            self.target_combo.addItem(label, value)

        self.refresh_button = QPushButton("Refresh status", top)
        self.refresh_button.setAccessibleName("Refresh status button")
        self.robot_kit_button = QPushButton("Robot kit", top)
        self.robot_kit_button.setAccessibleName("Robot kit inventory button")
        self.settings_button = QPushButton("Settings", top)
        self.settings_button.setAccessibleName("Settings button")

        row_a = QHBoxLayout()
        row_a.addWidget(title)
        row_a.addStretch(1)
        row_a.addWidget(target_label)
        row_a.addWidget(self.target_combo)
        row_a.addWidget(self.refresh_button)
        row_a.addWidget(self.robot_kit_button)
        row_a.addWidget(self.settings_button)

        row_b = QHBoxLayout()
        row_b.addWidget(self.mode_label)
        row_b.addWidget(self.ollama_label)
        row_b.addWidget(self.ports_label, stretch=1)

        top_layout.addLayout(row_a)
        top_layout.addLayout(row_b)

        # Panes ---------------------------------------------------------------
        self.project_panel = ProjectPanel(self)
        self.chat_panel = ChatPanel(self)
        self.build_panel = BuildPanel(self)

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.project_panel)
        splitter.addWidget(self.chat_panel)
        splitter.addWidget(self.build_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 2)

        # Footer: capability statement + standing safety notice ----------------
        self.labview_label = QLabel(self._capability.summary, self)
        self.labview_label.setWordWrap(True)
        self.labview_label.setAccessibleName("Native build capability")

        self.footer_label = QLabel(SAFETY_FOOTER, self)
        self.footer_label.setWordWrap(True)
        self.footer_label.setAccessibleName("Safety notice")
        self.footer_label.setStyleSheet("padding: 2px; font-weight: bold;")

        footer = QWidget(self)
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(0, 2, 0, 0)
        footer_layout.setSpacing(2)
        footer_layout.addWidget(self.labview_label)
        footer_layout.addWidget(self.footer_label)

        central = QWidget(self)
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(6, 6, 6, 6)
        central_layout.addWidget(top)
        central_layout.addWidget(splitter, stretch=1)
        central_layout.addWidget(footer)
        self.setCentralWidget(central)

        self.chat_panel.append_message(
            "system",
            "Local-only session. Submit a prompt to plan; a build starts only after "
            "you approve a VALID plan. Native VI generation is Windows-only and "
            "unverified on this machine.",
        )
        self.statusBar().showMessage("Ready. Planning only until you approve a valid plan.")

    def _connect_signals(self) -> None:
        self.project_panel.targetSelected.connect(self._on_target_selected)
        self.target_combo.currentIndexChanged.connect(self._on_combo_target_changed)
        self.chat_panel.planRequested.connect(self.start_plan)
        self.chat_panel.robotQuestionRequested.connect(self.start_robot_question)
        self.chat_panel.approveRequested.connect(self.start_build)
        self.chat_panel.reviseRequested.connect(self._on_revise)
        self.build_panel.cancel_button.clicked.connect(self.cancel_active_job)
        self.refresh_button.clicked.connect(self.refresh_status)
        self.settings_button.clicked.connect(self.open_settings)
        self.robot_kit_button.clicked.connect(self.open_robot_kit)

    def open_robot_kit(self) -> None:
        """Open a separate read-only kit catalog without starting any hardware job."""
        from labview_ai.ui.robot_kit_dialog import RobotKitDialog

        existing = getattr(self, "_robot_kit_dialog", None)
        if existing is not None and existing.isVisible():
            existing.raise_()
            existing.activateWindow()
            return
        self._robot_kit_dialog = RobotKitDialog(self)
        self._robot_kit_dialog.show()

    def _apply_capability(self) -> None:
        self.labview_label.setText(self._capability.summary)
        self.project_panel.set_native_build_note(self._capability.system)

    # ------------------------------------------------------------- targets ---
    def target(self) -> str:
        return str(self.target_combo.currentData())

    def set_target(self, target: str) -> None:
        index = self.target_combo.findData(target)
        if index >= 0:
            self.target_combo.setCurrentIndex(index)

    def _on_target_selected(self, target: str) -> None:
        index = self.target_combo.findData(target)
        if index >= 0 and index != self.target_combo.currentIndex():
            self.target_combo.blockSignals(True)
            self.target_combo.setCurrentIndex(index)
            self.target_combo.blockSignals(False)
        self.build_panel.set_target(target)
        self.statusBar().showMessage(f"Target changed to {target}.")

    def _on_combo_target_changed(self, index: int) -> None:
        target = str(self.target_combo.itemData(index))
        if self.project_panel.target() != target:
            self.project_panel.set_target(target)
        self.build_panel.set_target(target)

    # -------------------------------------------------------------- status ---
    def refresh_status(self) -> None:
        """Probe loopback Ollama status on a background worker (no public network)."""
        if "probe" in self._jobs:
            return
        self.refresh_button.setEnabled(False)
        self.ollama_label.setText("Ollama: checking 127.0.0.1 …")
        job = FunctionJob(lambda: self._probe.probe(), label="Status probe")
        job.signals.succeeded.connect(self._on_probe_status)
        job.signals.failed.connect(self._on_probe_failed)
        job.signals.cancelled.connect(self._on_probe_cancelled)
        self._jobs["probe"] = job
        self._pool.start(job)

    def _on_probe_status(self, status: object) -> None:
        self._jobs.pop("probe", None)
        self.refresh_button.setEnabled(True)
        if isinstance(status, OllamaStatus):
            state_text = {
                "reachable": "Ollama: reachable",
                "not_running": "Ollama: NOT RUNNING",
                "error": "Ollama: error",
                "unknown": "Ollama: not checked",
            }.get(status.state, f"Ollama: {status.state}")
            self.ollama_label.setText(f"{state_text} (127.0.0.1:11434)")
            self.chat_panel.set_banner(
                f"Planner in use: {self._planner_source}. {status.detail}"
            )
            self.statusBar().showMessage(status.detail)
        else:
            self.ollama_label.setText("Ollama: unexpected probe result")

    def _on_probe_failed(self, summary: str, details: str) -> None:
        self._jobs.pop("probe", None)
        self.refresh_button.setEnabled(True)
        self.ollama_label.setText("Ollama: probe failed")
        self.build_panel.append_diagnostic(f"Status probe: {summary}")
        self.build_panel.diagnostics.setPlainText(f"{summary}\n\n{details}".strip())

    def _on_probe_cancelled(self) -> None:
        self._jobs.pop("probe", None)
        self.refresh_button.setEnabled(True)
        self.ollama_label.setText("Ollama: probe cancelled")

    # -------------------------------------------------- robot knowledge ---
    def start_robot_question(self) -> None:
        """Grounded read-only robot answer; bypasses the VI builder entirely."""
        if any(kind in self._jobs for kind in ("robot", "plan", "build")):
            return
        question = self.chat_panel.prompt_text().strip()
        if not question:
            self.chat_panel.append_message(
                "system", "Nothing to answer: enter a robot component or project question."
            )
            self.chat_panel.focus_prompt()
            return
        self.chat_panel.append_message("you", question)
        self.chat_panel.clear_prompt()
        # A new question must not reuse a previous VI's approval or candidate graph.
        self.chat_panel.clear_plan()
        self.build_panel.set_plan_status(None)
        self.build_panel.set_approval(False)
        self.chat_panel.set_busy(True)
        self.statusBar().showMessage("Looking up local robot knowledge...")
        from labview_ai.robot import answer_question

        job = FunctionJob(lambda: answer_question(question), label="Robot knowledge")
        job.signals.succeeded.connect(self._on_robot_answer)
        job.signals.failed.connect(self._on_robot_question_failed)
        job.signals.cancelled.connect(self._on_robot_question_cancelled)
        self._jobs["robot"] = job
        self._pool.start(job)

    def _on_robot_answer(self, result: object) -> None:
        from labview_ai.robot import GroundedAnswer

        self._finish_job("robot")
        if not isinstance(result, GroundedAnswer):
            self.chat_panel.append_message("system", "Robot lookup returned an invalid result.")
            return
        self.chat_panel.append_message("robot", f"[{result.intent}] {result.answer}")
        for action in result.next_actions[:5]:
            self.chat_panel.append_message("robot", f"Next check: {action}")
        for note in result.caveats[:3]:
            self.chat_panel.append_message("system", f"Evidence limit: {note}")
        for url in result.sources[:5]:
            self.chat_panel.append_message("system", f"Reference: {url}")
        self.statusBar().showMessage("Read-only robot knowledge; no VI or hardware action.")

    def _on_robot_question_failed(self, summary: str, details: str) -> None:
        self._finish_job("robot")
        self.build_panel.set_error(summary, details)
        self.chat_panel.append_message("system", f"Robot lookup failed: {summary}")

    def _on_robot_question_cancelled(self) -> None:
        self._finish_job("robot")
        self.chat_panel.append_message("system", "Robot lookup cancelled; no hardware action.")

    # ------------------------------------------------------------- planning ---
    def start_plan(self) -> None:
        """Send the prompt to the injected planner. Never calls the builder."""
        if "plan" in self._jobs or "build" in self._jobs or "robot" in self._jobs:
            return
        prompt = self.chat_panel.prompt_text().strip()
        if not prompt:
            self.chat_panel.append_message(
                "system", "Nothing to plan: the prompt is empty. Type a request first."
            )
            self.chat_panel.focus_prompt()
            return

        target = self.target()
        self.chat_panel.append_message("you", prompt)
        self.chat_panel.clear_prompt()
        self.chat_panel.set_busy(True)
        self.build_panel.set_plan_status(None)
        self.build_panel.set_approval(False)
        self.build_panel.set_running("planning")
        self.statusBar().showMessage("Planning…")

        request = GenerationRequest(prompt=prompt, target=target)
        job = FunctionJob(lambda: self._planner.plan(request), label="Planner")
        job.signals.succeeded.connect(self._on_plan_ready)
        job.signals.failed.connect(self._on_plan_failed)
        job.signals.cancelled.connect(self._on_plan_cancelled)
        self._jobs["plan"] = job
        self._pool.start(job)

    def _finish_job(self, kind: str) -> None:
        self._jobs.pop(kind, None)
        self.chat_panel.set_busy(False)

    def _on_plan_ready(self, result: object) -> None:
        self._finish_job("plan")
        if not isinstance(result, PlanResult):
            self.build_panel.set_error(
                "Planner returned an unexpected value",
                f"Expected PlanResult, got {type(result).__name__}: {result!r}",
            )
            return
        self.chat_panel.show_plan(result)
        self.build_panel.set_plan_status(result.status)
        self.build_panel.set_approval(False)
        self.build_panel.reset_for_new_plan()

        if result.status == "valid":
            self.chat_panel.append_message(
                "planner",
                f"Plan status: {plan_status_short(result.status)}. "
                "Approval is required before any build can start.",
            )
            self.statusBar().showMessage("Plan is VALID — review and approve to build.")
            self.chat_panel.reviewed_checkbox.setFocus()
        elif result.status == "draft":
            self.chat_panel.append_message(
                "planner",
                "Plan status: DRAFT. A draft is not validated and cannot be built.",
            )
            self.statusBar().showMessage("Plan is a DRAFT — not buildable.")
        else:
            self.chat_panel.append_message(
                "planner",
                "Plan status: BLOCKED. See the diagnostics for the exact reason; "
                "use Revise plan to try again.",
            )
            self.statusBar().showMessage("Plan BLOCKED — no build possible.")
        for diagnostic in result.diagnostics:
            self.chat_panel.append_message("system", f"Planner diagnostic: {diagnostic}")

    def _on_plan_failed(self, summary: str, details: str) -> None:
        self._finish_job("plan")
        self.build_panel.set_error(summary, details)
        self.build_panel.set_plan_status(None)
        self.chat_panel.append_message(
            "system", f"Planning error: {summary} — full details are in Diagnostics."
        )
        self.statusBar().showMessage("Planning failed — see diagnostics.")
        self.chat_panel.focus_prompt()

    def _on_plan_cancelled(self) -> None:
        self._finish_job("plan")
        self.build_panel.set_worker_cancelled()
        self.chat_panel.append_message(
            "system",
            "Planning cancelled by user. " + CANCEL_EXPLANATION,
        )
        self.statusBar().showMessage("Planning cancelled (software only).")
        self.chat_panel.focus_prompt()

    # --------------------------------------------------------------- build ---
    def start_build(self) -> None:
        """Call the builder for an explicitly approved, valid plan only."""
        if "plan" in self._jobs or "build" in self._jobs or "robot" in self._jobs:
            return
        plan = self.chat_panel.current_plan()
        # Fail closed: re-check every precondition instead of trusting the button.
        if plan is None or plan.spec is None or plan.status != "valid":
            self.chat_panel.append_message(
                "system",
                "Build refused: there is no VALID plan with a spec to build. "
                "The builder was not called.",
            )
            return
        if not self.chat_panel.approval_confirmed():
            self.chat_panel.append_message(
                "system",
                "Build refused: approval confirmation is unticked. The builder was not called.",
            )
            return

        timestamp = datetime.now().strftime("%H:%M:%S")
        self.chat_panel.append_message(
            "you", "Approved this plan and requested a build."
        )
        self.chat_panel.append_message(
            "system",
            "Calling BuilderPort.build(spec, approved=True). "
            "No .vi exists until the builder reports one with evidence.",
        )
        self.chat_panel.set_busy(True)
        self.build_panel.set_approval(True, detail=f"approved at {timestamp}")
        self.build_panel.set_running("building")
        self.statusBar().showMessage("Build request in progress…")

        spec = plan.spec
        job = FunctionJob(lambda: self._builder.build(spec, approved=True), label="Builder")
        job.signals.succeeded.connect(self._on_build_ready)
        job.signals.failed.connect(self._on_build_failed)
        job.signals.cancelled.connect(self._on_build_cancelled)
        self._jobs["build"] = job
        self._pool.start(job)

    def _on_build_ready(self, result: object) -> None:
        self._finish_job("build")
        if not isinstance(result, BuildResult):
            self.build_panel.set_error(
                "Builder returned an unexpected value",
                f"Expected BuildResult, got {type(result).__name__}: {result!r}",
            )
            return
        self.build_panel.set_build_result(result)
        summary = " ".join(describe_build(result).split())
        self.chat_panel.append_message("builder", summary)
        if result.state == "mock_only":
            self.chat_panel.append_message(
                "system",
                "Reminder: MOCK_ONLY is a simulated job report. No .vi file was created "
                "and nothing was deployed to hardware.",
            )
            self.statusBar().showMessage("MOCK_ONLY — no .vi was generated.")
        elif result.state == "completed":
            self.chat_panel.append_message(
                "system",
                "Native builder reported COMPLETED. Verify the artifacts and validation "
                "level before trusting the result.",
            )
            self.statusBar().showMessage("Native build completed — verify evidence.")
        else:
            self.statusBar().showMessage(f"Build finished: {result.state}.")

    def _on_build_failed(self, summary: str, details: str) -> None:
        self._finish_job("build")
        self.build_panel.set_error(summary, details)
        self.chat_panel.append_message(
            "system", f"Builder error: {summary} — full details are in Diagnostics."
        )
        self.statusBar().showMessage("Build failed — see diagnostics.")

    def _on_build_cancelled(self) -> None:
        self._finish_job("build")
        self.build_panel.set_worker_cancelled()
        self.chat_panel.append_message(
            "system", "Build request cancelled by user. " + CANCEL_EXPLANATION
        )
        self.statusBar().showMessage("Build cancelled (software only).")

    # ------------------------------------------------------------- cancel ----
    def cancel_active_job(self) -> None:
        """Request cooperative cancellation of the in-flight plan/build job."""
        for kind in ("plan", "build"):
            job = self._jobs.get(kind)
            if job is not None:
                job.cancel()
                self.build_panel.set_cancel_requested()
                self.chat_panel.append_message(
                    "system",
                    "Cancel requested — waiting for the in-flight call to return. "
                    + CANCEL_EXPLANATION,
                )
                self.statusBar().showMessage("Cancel requested (software only).")
                return

    def active_job_kinds(self) -> tuple[str, ...]:
        return tuple(sorted(self._jobs))

    # ------------------------------------------------------------ settings ----
    def open_settings(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Settings (read-only in this milestone)")
        dialog.setAccessibleName("Settings")
        form = QFormLayout(dialog)
        rows = (
            ("Planner port", self._planner_source),
            ("Builder port", self._builder_source),
            ("Ollama endpoint", "http://127.0.0.1:11434 (loopback only)"),
            ("Platform", platform.platform()),
            ("Native VI build", self._capability.summary),
            ("Model / workspace settings", "owned by core agent configuration, not yet wired"),
        )
        for label, value in rows:
            field = QLabel(value, dialog)
            field.setWordWrap(True)
            field.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(label, field)
        note = QLabel(
            "The UI stores no secrets and makes no external network calls. "
            "Planning without Ollama uses the labelled offline template demo (not AI).",
            dialog,
        )
        note.setWordWrap(True)
        form.addRow("Notes:", note)
        close = QPushButton("Close", dialog)
        close.clicked.connect(dialog.accept)
        form.addRow(close)
        dialog.resize(560, 320)
        self._settings_dialog = dialog
        dialog.show()

    # -------------------------------------------------------------- misc -----
    def _on_revise(self) -> None:
        self.build_panel.set_approval(False)
        self.statusBar().showMessage("Approval cleared — edit the prompt and plan again.")
        self.chat_panel.focus_prompt()

    def shutdown(self, timeout_ms: int = 5000) -> None:
        """Cancel outstanding jobs and wait for the pool so close() is clean."""
        for job in self._jobs.values():
            job.cancel()
        self._pool.waitForDone(timeout_ms)
        self._jobs.clear()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt API
        self.shutdown()
        super().closeEvent(event)

    def smoke_summary(self) -> str:
        """Short machine-readable proof line used by ``--smoke`` mode."""
        return (
            f"title={self.windowTitle()!r} target={self.target()} "
            f"plan={self.chat_panel.plan_status_label.text()!r} "
            f"build={self.build_panel.build_state_text()!r} "
            f"capability={self._capability.system}:{self._capability.native_build_supported}"
        )


__all__ = ["MainWindow", "SAFETY_FOOTER", "TARGETS"]
