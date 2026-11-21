"""Main window: three-pane shell wiring the panels to injected ports.

Responsibilities:

- Instantiate with injected ``PlannerPort`` / ``BuilderPort`` (no NI imports).
- Run every potentially blocking port call on a ``QThreadPool`` worker.
- Enforce the approval gate: the builder is called only from the explicit
  approval action, with ``approved=True``, and never when a prompt is submitted.
- Show truthful plan/build/validation states and offline diagnostics.
"""
from __future__ import annotations

import json
import platform
import re
import sqlite3
from datetime import datetime
from typing import Any

from PySide6.QtCore import QSettings, Qt, QThreadPool, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from labview_ai.bridge import SpecValidation, validate_spec
from labview_ai.bridge.native_adapter import native_add_supported
from labview_ai.contracts import (
    BuilderPort,
    BuildResult,
    GenerationRequest,
    PlannerPort,
    PlanResult,
)
from labview_ai.robot.vision import Block
from labview_ai.ui.build_panel import BuildPanel
from labview_ai.ui.chat_panel import ChatPanel
from labview_ai.ui.component_explorer import ComponentExplorer, Dashboard
from labview_ai.ui.electrical_panel import ElectricalPanel
from labview_ai.ui.health import (
    HealthProbe,
    OllamaProbe,
    OllamaStatus,
    PlatformCapability,
    current_capability,
)
from labview_ai.ui.manipulation_panel import ManipulationPanel
from labview_ai.ui.mechanical_panel import MechanicalPanel
from labview_ai.ui.mission_panel import MissionPanel
from labview_ai.ui.myrio_panel import MyRIOPanel
from labview_ai.ui.navigation_panel import NavigationPanel
from labview_ai.ui.ports import LoadedPorts, load_ports
from labview_ai.ui.project_panel import ProjectPanel
from labview_ai.ui.research_panel import ResearchPanel
from labview_ai.ui.sensor_panel import SensorPanel
from labview_ai.ui.states import CANCEL_EXPLANATION, describe_build, plan_status_short
from labview_ai.ui.theme import apply_theme
from labview_ai.ui.vision_panel import VisionPanel
from labview_ai.ui.workers import FunctionJob
from labview_ai.ui.workspace_panels import HistoryPanel, LayoutPanel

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
        session_store: Any = None,
        settings: QSettings | None = None,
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
        self._session_store = session_store
        self._research_store = None
        if getattr(session_store, "path", None) is not None:
            from labview_ai.robot.research import ResearchStore

            try:
                self._research_store = ResearchStore(session_store.path.parent / "research" / "sources.sqlite3")
            except (OSError, sqlite3.Error):
                # Research storage should not block the existing offline workspace.
                pass
        self._session_id: str | None = None
        self._component_context: str | None = None
        self._settings = settings
        self._plan_revision = 0
        self._pending_revision = 0

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(4)
        self._jobs: dict[str, FunctionJob] = {}
        self._plan_cancelled = False

        self.setWindowTitle("Robot Engineering Assistant — LabVIEW AI Copilot 2019")
        self.setMinimumSize(1024, 640)
        self.resize(1280, 720)

        self._build_ui()
        self._connect_signals()
        self._apply_capability()
        self.refresh_history()
        self._theme = str(settings.value("theme", "system")) if settings else "system"
        apply_theme(self, self._theme)

        if probe_on_start:
            QTimer.singleShot(0, self.refresh_status)

    # ------------------------------------------------------------------ UI ---
    def _build_ui(self) -> None:
        # Top bar -------------------------------------------------------------
        top = QWidget(self)
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(8, 6, 8, 6)
        top_layout.setSpacing(4)

        title = QLabel("Robot Engineering Assistant", top)
        title.setObjectName("app_title")
        font = title.font()
        font.setBold(True)
        font.setPointSize(font.pointSize() + 2)
        title.setFont(font)

        self.mode_label = QLabel("LOCAL-ONLY workspace · MOCK_ONLY builder", top)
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
        self.new_session_button = QPushButton("New session", top)
        self.new_session_button.setAccessibleName("New conversation")

        row_a = QHBoxLayout()
        row_a.addWidget(title)
        row_a.addStretch(1)
        row_a.addWidget(self.new_session_button)
        row_a.addWidget(target_label)
        row_a.addWidget(self.target_combo)
        row_a.addWidget(self.refresh_button)
        row_a.addWidget(self.robot_kit_button)
        row_a.addWidget(self.settings_button)

        row_b = QHBoxLayout()
        row_b.addWidget(self.mode_label)
        row_b.addWidget(self.ollama_label)
        self.ports_label.setVisible(False)
        self.mode_label.setToolTip(self.ports_label.text())

        top_layout.addLayout(row_a)
        top_layout.addLayout(row_b)

        # Panes ---------------------------------------------------------------
        self.project_panel = ProjectPanel(self)
        self.chat_panel = ChatPanel(self)
        self.build_panel = BuildPanel(self)
        self.inspector_tabs = QTabWidget(self)
        self.inspector_tabs.setAccessibleName("Plan and build inspector")
        self.chat_panel.layout().removeWidget(self.chat_panel.review_group)
        self.inspector_tabs.addTab(self.chat_panel.review_group, "Plan review")
        self.inspector_tabs.addTab(self.build_panel, "Build evidence")

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.project_panel)
        splitter.addWidget(self.chat_panel)
        splitter.addWidget(self.inspector_tabs)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 2)
        splitter.setSizes([240, 550, 380])
        self.workspace_tabs = QTabWidget(self)
        self.workspace_tabs.setAccessibleName("Engineering workspace sections")
        self.workspace_tabs.addTab(splitter, "Assistant")
        self.components_panel = ComponentExplorer(self)
        self.layout_panel = LayoutPanel(self)
        self.history_panel = HistoryPanel(self)
        self.workspace_tabs.addTab(self.components_panel, "Components")
        self.workspace_tabs.addTab(self.layout_panel, "Layout")
        self.workspace_tabs.addTab(self.history_panel, "History")
        self.dashboard = Dashboard(self.components_panel.catalog, self)
        self.workspace_tabs.addTab(self.dashboard, "Overview")
        self.research_panel = ResearchPanel(
            self._research_store, self.components_panel.components, self._pool, self
        )
        self.workspace_tabs.addTab(self.research_panel, "Research & Sources")
        self.myrio_panel = MyRIOPanel(self._pool, self)
        self.workspace_tabs.addTab(self.myrio_panel, "myRIO Connection")
        self.sensor_panel = SensorPanel(self._settings, self)
        self.workspace_tabs.addTab(self.sensor_panel, "Sensor Diagnostics")
        self.electrical_panel = ElectricalPanel(
            self._settings, self.components_panel.components, self.sensor_panel.reservation_snapshot,
            self,
        )
        self.workspace_tabs.addTab(self.electrical_panel, "Electrical Engineering")
        self.mechanical_panel = MechanicalPanel(
            self._settings, self.components_panel.catalog, self._pool,
            self.electrical_panel.motor_identities, self,
        )
        self.workspace_tabs.addTab(self.mechanical_panel, "Mechanical Engineering")
        self.navigation_panel = NavigationPanel(
            self._settings, self._pool, self.electrical_panel.motor_identities,
            self.mechanical_panel.motor_identities, self,
        )
        self.workspace_tabs.addTab(self.navigation_panel, "Navigation Simulation")
        self.vision_panel = VisionPanel(self._settings, lambda: self.navigation_panel.sim, self)
        self.workspace_tabs.addTab(self.vision_panel, "Vision Simulation")
        self.vision_panel.preview_requested.connect(self._preview_vision_target)
        self.sensor_panel.open_vision.connect(lambda: self.workspace_tabs.setCurrentWidget(self.vision_panel))
        self.manipulation_panel = ManipulationPanel(
            self._settings, self._manipulation_navigation, self.vision_panel.scenario, self
        )
        self.workspace_tabs.addTab(self.manipulation_panel, "Manipulation Simulation")
        self.mission_panel = MissionPanel(self._settings, self)
        self.workspace_tabs.addTab(self.mission_panel, "Autonomous Mission Simulation")
        self.components_panel.sources_requested.connect(self.open_component_sources)
        self.dashboard.open_category.connect(self.open_component_category)
        self.dashboard.open_section.connect(self.open_workspace_section)
        self.dashboard.open_session.connect(self.restore_session)
        self.components_panel.ask_component.connect(self.ask_about_component)

        # Footer: capability statement + standing safety notice ----------------
        self.labview_label = QLabel(self._capability.summary, self)
        self.labview_label.setWordWrap(True)
        self.labview_label.setAccessibleName("Native build capability")

        self.footer_label = QLabel(SAFETY_FOOTER, self)
        self.footer_label.setWordWrap(True)
        self.footer_label.setAccessibleName("Safety notice")

        footer = QWidget(self)
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(0, 2, 0, 0)
        footer_layout.setSpacing(2)
        self.labview_label.setVisible(False)
        self.footer_label.setToolTip(self._capability.summary)
        footer_layout.addWidget(self.footer_label)

        central = QWidget(self)
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(6, 6, 6, 6)
        central_layout.addWidget(top)
        central_layout.addWidget(self.workspace_tabs, stretch=1)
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
        self.chat_panel.validate_button.clicked.connect(self.validate_specification)
        self.chat_panel.native_button.clicked.connect(self.start_native_request)
        self.chat_panel.reviseRequested.connect(self._on_revise)
        self.build_panel.cancel_button.clicked.connect(self.cancel_active_job)
        self.refresh_button.clicked.connect(self.refresh_status)
        self.settings_button.clicked.connect(self.open_settings)
        self.robot_kit_button.clicked.connect(self.open_robot_kit)
        self.new_session_button.clicked.connect(self.new_session)
        self.chat_panel.prompt_edit.textChanged.connect(self.invalidate_plan)
        self.chat_panel.messageAppended.connect(self._persist_message)
        self.history_panel.sessionRequested.connect(self.restore_session)
        self.history_panel.refreshRequested.connect(self.refresh_history)
        self.workspace_tabs.currentChanged.connect(self._on_workspace_changed)
        self.refresh_history()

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
        self.invalidate_plan()
        index = self.target_combo.findData(target)
        if index >= 0 and index != self.target_combo.currentIndex():
            self.target_combo.blockSignals(True)
            self.target_combo.setCurrentIndex(index)
            self.target_combo.blockSignals(False)
        self.build_panel.set_target(target)
        self.statusBar().showMessage(f"Target changed to {target}.")

    def _on_combo_target_changed(self, index: int) -> None:
        self.invalidate_plan()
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
    def open_workspace_section(self, name: str) -> None:
        for index in range(self.workspace_tabs.count()):
            if self.workspace_tabs.tabText(index) == name:
                self.workspace_tabs.setCurrentIndex(index)
                return

    def _preview_vision_target(self, xy) -> None:
        self.navigation_panel.preview_vision_target(xy)
        self.workspace_tabs.setCurrentWidget(self.navigation_panel)

    def _manipulation_navigation(self):
        nav = self.navigation_panel
        pose, stationary = nav.virtual_chassis()
        return pose, stationary, tuple(
            Block(box.x, box.y, box.width, box.height, .65)
            for box in nav.sim.scenario.obstacles
        )

    def open_component_sources(self, identifier: str) -> None:
        self.research_panel.open_component(identifier)
        self.workspace_tabs.setCurrentWidget(self.research_panel)

    def open_component_category(self, name: str) -> None:
        categories = {
            "mechanics": "mechanical",
            "low_level_control": "control",
            "manipulation": "manipulator",
            "ai_assistant": "software",
        }
        if name == "documents":
            self.open_workspace_section("History")
            return
        panel = self.components_panel
        panel.search.clear()
        panel.evidence.setCurrentIndex(0)
        index = panel.category.findText(categories.get(name, name))
        panel.category.setCurrentIndex(max(index, 0))
        self.workspace_tabs.setCurrentWidget(panel)

    def ask_about_component(self, identifier: str) -> None:
        if any(kind in self._jobs for kind in ("robot", "plan", "build")):
            self.statusBar().showMessage("Finish or cancel the current request first.")
            return
        component = self.components_panel.components[identifier]
        self._component_context = identifier
        self.chat_panel.banner.setToolTip(f"Selected component: {component['name']}")
        self.open_workspace_section("Assistant")
        self.chat_panel.prompt_edit.setPlainText(f"What does the {component['name']} do?")
        self.start_robot_question()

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
        research_prefix = re.match(r"(?:research|datasheet):\s*", question, re.I)
        self.chat_panel.append_message("you", question, persist=research_prefix is None)
        self.chat_panel.clear_prompt()
        # A new question must not reuse a previous VI's approval or candidate graph.
        self.chat_panel.clear_plan()
        self.build_panel.set_plan_status(None)
        self.build_panel.set_approval(False)
        self.chat_panel.set_busy(True)
        self.statusBar().showMessage("Looking up local robot knowledge...")
        from labview_ai.robot import GroundedAnswer, answer_question

        context = self._component_context
        follow_up = re.search(r"\b(it|its|this part|this component|what about)\b", question, re.I)
        lookup = f"{context}: {question}" if context and follow_up else question
        if len(lookup) > 500:
            lookup = question
        if research_prefix:
            store = self._research_store
            research_query = question[research_prefix.end():]

            def answer_local():
                response = (
                    store.answer_question(research_query) if store is not None else
                    "Local source storage is unavailable. Open Research & Sources to check its status."
                )
                return GroundedAnswer(
                    intent="local_pdf", answer=response, components=(), next_actions=(),
                    sources=(), caveats=(),
                )

            job = FunctionJob(answer_local, label="Local PDF lookup")
        else:
            job = FunctionJob(lambda: answer_question(lookup), label="Robot knowledge")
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
        if result.intent == "component_lookup" and len(result.components) == 1:
            self._component_context = result.components[0]
        self.chat_panel.set_technical_details(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        self.chat_panel.append_message("robot", result.answer, persist=result.intent != "local_pdf")
        for application in result.applications[:1]:
            self.chat_panel.append_message("robot", f"Practical use: {application}")
        for note in result.caveats[:2]:
            self.chat_panel.append_message("system", f"Evidence limit: {note}")
        for url in result.sources[:2]:
            self.chat_panel.append_message("system", f"Reference: {url}")
        for action in result.next_actions[:1]:
            self.chat_panel.append_message("robot", f"Next check: {action}")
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
        self.invalidate_plan()
        self.chat_panel.append_message("you", prompt)
        self.chat_panel.clear_prompt()
        self._pending_revision = self._plan_revision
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
        if self._pending_revision != self._plan_revision:
            self.build_panel.set_plan_status(None)
            self.build_panel.set_idle()
            self.chat_panel.append_message("system", "Plan discarded because the target changed.")
            return
        if not isinstance(result, PlanResult):
            self.build_panel.set_error(
                "Planner returned an unexpected value",
                f"Expected PlanResult, got {type(result).__name__}: {result!r}",
            )
            return
        self.chat_panel.show_plan(result)
        self.inspector_tabs.setCurrentIndex(0)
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
        self.invalidate_plan()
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
    def _show_vi_diagnostics(self, message: str) -> None:
        self.inspector_tabs.setCurrentIndex(1)
        self.build_panel.append_diagnostic(message)
        self.build_panel.show_diagnostics()

    def validate_specification(self) -> SpecValidation | None:
        plan = self.chat_panel.current_plan()
        if plan is None or plan.spec is None:
            self._show_vi_diagnostics("SPEC_MISSING: generate a VI plan first.")
            return None
        report = validate_spec(plan.spec)
        if not report.ok:
            self._show_vi_diagnostics("\n".join(report.diagnostics))
            return None
        self._show_vi_diagnostics("SPEC_VALID: local schema and graph checks passed. No VI was built.")
        return report

    def start_native_request(self) -> None:
        if self._jobs or not self.chat_panel.can_approve():
            self._show_vi_diagnostics("NATIVE_APPROVAL_REQUIRED: review and approve the current plan.")
            return
        if self.target() != "host":
            self._show_vi_diagnostics("NATIVE_TARGET_UNSUPPORTED: use the local host target.")
            return
        report = self.validate_specification()
        if report is None:
            return
        if not native_add_supported(report):
            self._show_vi_diagnostics(
                "NATIVE_SCOPE_UNSUPPORTED: the milestone covers one host DBL Add node "
                "with inputs A and B and one result indicator."
            )
            return
        readiness = getattr(self._builder, "native_readiness", None)
        details = readiness().diagnostics if callable(readiness) else ()
        self._show_vi_diagnostics(
            "\n".join((
                "NATIVE_BUILD_BLOCKED: native Add VI generation requires a verified M0 "
                "save, reopen, functional test and Windows dispatcher.",
                *details,
            ))
        )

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
        if plan.spec.get("vi", {}).get("target") != self.target():
            self.invalidate_plan()
            self.chat_panel.append_message("system", "Build refused: plan target changed.")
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
        self.inspector_tabs.setCurrentIndex(1)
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
        self.refresh_history()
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
        for kind in ("plan", "build", "robot"):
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

    def invalidate_plan(self) -> None:
        """Any editable input invalidates both the candidate and its authorization."""
        self._plan_revision += 1
        self.chat_panel.clear_plan()
        self.build_panel.set_plan_status(None)
        self.build_panel.set_approval(False)

    def _on_workspace_changed(self, index: int) -> None:
        if self.workspace_tabs.widget(index) is self.layout_panel:
            self.layout_panel.load()
        elif self.workspace_tabs.widget(index) is self.history_panel:
            self.refresh_history()
        elif self.workspace_tabs.widget(index) is self.dashboard:
            self.refresh_history()
        elif self.workspace_tabs.widget(index) is self.electrical_panel:
            self.electrical_panel.refresh_review()
        elif self.workspace_tabs.widget(index) is self.mechanical_panel:
            self.mechanical_panel.activate()
        elif self.workspace_tabs.widget(index) is self.navigation_panel:
            self.navigation_panel.refresh_links()
        elif self.workspace_tabs.widget(index) is self.vision_panel:
            self.vision_panel.activate()

    def new_session(self) -> None:
        if any(k in self._jobs for k in ("plan", "build", "robot")):
            self.statusBar().showMessage("Finish or cancel the current request before changing sessions.")
            return
        self._session_id = None
        self._component_context = None
        self.chat_panel.banner.setToolTip("")
        self.chat_panel.set_technical_details("")
        self.invalidate_plan()
        self.chat_panel.transcript.clear()
        self.chat_panel.clear_prompt()
        self.build_panel.reset_for_new_plan()
        self.workspace_tabs.setCurrentIndex(0)
        self.chat_panel.append_message("system", "New local conversation. No build is approved.")
        self.chat_panel.focus_prompt()

    def _persist_message(self, role: str, text: str) -> None:
        if self._session_store is None:
            return
        stored_role = "user" if role == "you" else "system" if role == "system" else "assistant"
        if self._session_id is None and stored_role != "user":
            return
        try:
            if self._session_id is None:
                self._session_id = self._session_store.create_session(text[:200])
            self._session_store.append_message(self._session_id, stored_role, text)
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.history_panel.note.setText(f"History could not be saved: {type(exc).__name__}")
            self.statusBar().showMessage("History save failed; this conversation may not survive restart.")

    def restore_session(self, session_id: str) -> None:
        if self._session_store is None or any(k in self._jobs for k in ("plan", "build", "robot")):
            return
        try:
            messages = self._session_store.messages(session_id)
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.history_panel.note.setText(f"History could not be loaded: {type(exc).__name__}")
            return
        self.new_session()
        self._session_id = session_id
        self.chat_panel.transcript.clear()
        for message in messages:
            role = {"user": "you", "assistant": "robot"}.get(message.role, "system")
            self.chat_panel.append_message(role, message.text, persist=False)
        self.chat_panel.append_message(
            "system", "Restored transcript only. Generate and review a new plan before building.",
            persist=False,
        )

    def refresh_history(self) -> None:
        panel = self.history_panel
        panel.sessions.clear()
        panel.builds.clear()
        panel.details.clear()
        sessions = []
        try:
            if self._session_store is not None:
                sessions = self._session_store.list_sessions()
                for session in sessions:
                    item = QListWidgetItem(f"{session.title}  ·  {session.updated_at[:16]}")
                    item.setData(Qt.ItemDataRole.UserRole, session.id)
                    panel.sessions.addItem(item)
                panel.note.setText(f"Local history: {self._session_store.path}")
            else:
                panel.note.setText("Session persistence is disabled for this window.")
            history = getattr(self._builder, "history", None)
            if callable(history):
                for entry in history(limit=100):
                    item = QTreeWidgetItem(panel.builds, [
                        entry.vi_name or entry.job_id, entry.state, entry.validation_level,
                        entry.created_at[:19],
                    ])
                    item.setData(0, Qt.ItemDataRole.UserRole, "\n".join([
                        f"Job: {entry.job_id}", f"Target: {entry.target}",
                        f"Backend: {entry.backend}", f"State: {entry.state}",
                        f"Validation: {entry.validation_level}", *entry.diagnostics,
                        "Artifacts:", *entry.artifacts,
                    ]))
        except (OSError, ValueError, sqlite3.Error) as exc:
            panel.note.setText(f"History unavailable: {type(exc).__name__}: {exc}")
        self.dashboard.set_recent(sessions)

    # ------------------------------------------------------------ settings ----
    def open_settings(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Settings — Robot Engineering Assistant")
        dialog.setAccessibleName("Settings")
        form = QFormLayout(dialog)
        rows = (
            ("Planner port", self._planner_source),
            ("Builder port", self._builder_source),
            ("Ollama endpoint", "http://127.0.0.1:11434 (loopback only)"),
            ("Platform", platform.platform()),
            ("Native VI build", self._capability.summary),
            ("Workspace", str(getattr(self._session_store, "path", "Persistence disabled"))),
        )
        for label, value in rows:
            field = QLabel(value, dialog)
            field.setWordWrap(True)
            field.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(label, field)
        note = QLabel(
            "Robot questions use local source-backed knowledge. The optional Ollama model "
            "is used only for VI planning and must already be installed. No model is downloaded.",
            dialog,
        )
        note.setWordWrap(True)
        form.addRow("Notes:", note)
        self.theme_combo = QComboBox(dialog)
        for value in ("system", "light", "dark"):
            self.theme_combo.addItem(value.title(), value)
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(self._theme))
        form.addRow("Appearance", self.theme_combo)
        self.planner_combo = QComboBox(dialog)
        self.planner_combo.addItem("Offline template (no AI)", "offline")
        self.planner_combo.addItem("Local Ollama (explicit opt-in)", "ollama")
        self.planner_combo.setCurrentIndex(1 if hasattr(self._planner, "model") else 0)
        form.addRow("VI planner", self.planner_combo)
        self.model_edit = QLineEdit(str(getattr(self._planner, "model", "")), dialog)
        self.model_edit.setPlaceholderText("Name of an already installed local model")
        self.model_edit.setMaxLength(200)
        form.addRow("Ollama model", self.model_edit)
        error = QLabel(dialog)
        error.setWordWrap(True)
        form.addRow(error)
        apply_button = QPushButton("Apply settings", dialog)
        apply_button.setEnabled(not any(k in self._jobs for k in ("plan", "build", "robot")))

        def apply():
            try:
                self.configure_planner(
                    str(self.planner_combo.currentData()), self.model_edit.text().strip()
                )
            except ValueError as exc:
                error.setText(str(exc))
                return
            self._theme = str(self.theme_combo.currentData())
            apply_theme(self, self._theme)
            if self._settings is not None:
                self._settings.setValue("theme", self._theme)
                self._settings.setValue("planner", self.planner_combo.currentData())
                self._settings.setValue("model", self.model_edit.text().strip())
                self._settings.sync()
            dialog.accept()

        apply_button.clicked.connect(apply)
        form.addRow(apply_button)
        close = QPushButton("Close", dialog)
        close.clicked.connect(dialog.accept)
        form.addRow(close)
        dialog.resize(620, 540)
        self._settings_dialog = dialog
        dialog.show()

    def configure_planner(self, mode: str, model: str = "") -> None:
        if any(k in self._jobs for k in ("plan", "build", "robot")):
            raise ValueError("Finish the active request before changing the planner.")
        from labview_ai.core import OfflinePlanner
        from labview_ai.core.ollama import OllamaPlanner
        if mode == "offline":
            planner = OfflinePlanner()
            source = "OfflinePlanner (deterministic template, not AI)"
        elif mode == "ollama":
            planner = OllamaPlanner(model)
            source = f"OllamaPlanner: {model} (127.0.0.1 only)"
        else:
            raise ValueError("Unknown planner selection")
        self._planner = planner
        self._planner_source = source
        self.invalidate_plan()
        self.ports_label.setText(f"Planner: {source} · Builder: {self._builder_source}")
        self.mode_label.setToolTip(self.ports_label.text())
        self.chat_panel.set_banner(source)

    # -------------------------------------------------------------- misc -----
    def _on_revise(self) -> None:
        self.build_panel.set_approval(False)
        self.statusBar().showMessage("Approval cleared — edit the prompt and plan again.")
        self.chat_panel.focus_prompt()

    def shutdown(self, timeout_ms: int = 5000) -> None:
        """Cancel outstanding jobs and wait for the pool so close() is clean."""
        self.navigation_panel.stop()
        self.vision_panel.stop()
        self.manipulation_panel.stop()
        self.mission_panel.shutdown()
        self.sensor_panel.stop_simulation()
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
