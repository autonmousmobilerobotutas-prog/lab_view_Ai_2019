"""Middle pane: prompt/chat transcript plus plan review with an approval gate.

The approval gate is mandatory: ``approveRequested`` is only ever emitted from
the explicit "Approve and request build" button, and the button is enabled only
when the latest plan is ``valid`` **and** the reviewer ticks the confirmation
checkbox. Submitting a prompt never touches the builder.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from labview_ai.contracts import PlanResult
from labview_ai.ui.ports import looks_like_reference
from labview_ai.ui.states import plan_status_label

ROLE_PREFIX = {
    "you": "[You]",
    "planner": "[Planner]",
    "builder": "[Builder]",
    "system": "[System]",
    "robot": "[Robot assistant]",
}


class ChatPanel(QWidget):
    """Prompt input, transcript and plan review."""

    planRequested = Signal()
    robotQuestionRequested = Signal()
    approveRequested = Signal()
    reviseRequested = Signal()
    messageAppended = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAccessibleName("Chat and plan review")
        self._plan: PlanResult | None = None
        self._busy = False

        # --- status banner (offline / Ollama) --------------------------------
        self.banner = QLabel(self)
        self.banner.setWordWrap(True)
        self.banner.setAccessibleName("Planner availability banner")

        # --- transcript -------------------------------------------------------
        self.transcript = QListWidget(self)
        self.transcript.setAccessibleName("Conversation transcript")
        self.transcript.setAccessibleDescription(
            "Every message is prefixed with its speaker label: [You], [Planner], "
            "[Builder] or [System]."
        )
        self.transcript.setAlternatingRowColors(True)
        self.transcript.setWordWrap(True)
        self.transcript.setTextElideMode(Qt.TextElideMode.ElideNone)

        # --- prompt -----------------------------------------------------------
        self.prompt_edit = QPlainTextEdit(self)
        self.prompt_edit.setAccessibleName("Prompt input")
        self.prompt_edit.setAccessibleDescription(
            "Describe the VI to plan. Press Control+Enter to send it to the planner."
        )
        self.prompt_edit.setPlaceholderText(
            "Describe the VI, e.g. 'Create a VI with two numeric controls and a "
            "numeric indicator that displays their sum'  (Ctrl+Enter to plan)"
        )
        self.prompt_edit.setFixedHeight(88)

        self.plan_button = QPushButton("Generate VI Plan", self)
        self.plan_button.setAccessibleName("Plan button")
        self.plan_button.setAccessibleDescription(
            "Send the prompt to the planner. This never starts a build."
        )
        self.plan_button.setDefault(False)

        self.ask_robot_button = QPushButton("Ask robot", self)
        self.ask_robot_button.setObjectName("primary")
        self.ask_robot_button.setAccessibleName("Ask robot knowledge question")
        self.ask_robot_button.setAccessibleDescription(
            "Read-only question answering from local kit metadata; never runs LabVIEW or motors."
        )

        self.clear_button = QPushButton("Clear transcript", self)
        self.clear_button.setAccessibleName("Clear transcript button")

        prompt_row = QHBoxLayout()
        prompt_row.addWidget(self.ask_robot_button)
        prompt_row.addWidget(self.plan_button)
        prompt_row.addStretch(1)
        prompt_row.addWidget(self.clear_button)

        # --- plan review ------------------------------------------------------
        self.review_group = QGroupBox("Plan review", self)
        self.review_group.setAccessibleName("Plan review")
        self.review_group.setCheckable(False)

        self.plan_status_label = QLabel("No plan yet — submit a prompt to plan.", self)
        self.plan_status_label.setWordWrap(True)
        self.plan_status_label.setAccessibleName("Plan status")

        self.outline = QTreeWidget(self)
        self.outline.setHeaderLabels(["Element", "Detail"])
        self.outline.setAccessibleName("Plan outline")
        self.outline.setAccessibleDescription(
            "Controls, indicators, nodes and connections proposed by the planner."
        )
        self.outline.setMinimumHeight(140)

        self.diagnostics_list = QListWidget(self)
        self.diagnostics_list.setAccessibleName("Plan diagnostics")
        self.diagnostics_list.setAlternatingRowColors(True)
        self.diagnostics_list.setWordWrap(True)
        self.diagnostics_list.setTextElideMode(Qt.TextElideMode.ElideNone)

        self.provenance_label = QLabel("Provenance: none", self)
        self.provenance_label.setWordWrap(True)
        self.provenance_label.setAccessibleName("Plan provenance")

        self.reviewed_checkbox = QCheckBox(
            "I reviewed and approve this plan", self
        )
        self.reviewed_checkbox.setAccessibleName("Plan approval confirmation")
        self.reviewed_checkbox.setAccessibleDescription(
            "Required. Approval applies to this plan only and resets when a new plan arrives."
        )
        self.reviewed_checkbox.setEnabled(False)

        self.approve_button = QPushButton("Approve and build", self)
        self.approve_button.setToolTip("Ctrl+Shift+Enter")
        self.approve_button.setAccessibleName("Approve and build button")
        self.approve_button.setAccessibleDescription(
            "Sends the approved spec to the builder. Only enabled for a valid plan "
            "that you have confirmed reviewing."
        )
        self.approve_button.setEnabled(False)
        self.validate_button = QPushButton("Validate Specification", self)
        self.validate_button.setEnabled(False)
        self.native_button = QPushButton("Build Native VI", self)
        self.native_button.setToolTip("Check native build prerequisites for the approved host plan.")
        self.native_button.setEnabled(False)

        self.revise_button = QPushButton("Revise plan", self)
        self.revise_button.setAccessibleName("Revise plan button")
        self.revise_button.setAccessibleDescription(
            "Discard the current approval and return focus to the prompt."
        )
        self.revise_button.setEnabled(False)

        action_row = QHBoxLayout()
        action_row.addWidget(self.approve_button)
        action_row.addWidget(self.revise_button)
        validation_row = QHBoxLayout()
        validation_row.addWidget(self.validate_button)
        validation_row.addWidget(self.native_button)

        review_layout = QVBoxLayout(self.review_group)
        review_layout.addWidget(self.plan_status_label)
        review_layout.addWidget(self.outline, stretch=1)
        review_layout.addWidget(QLabel("Diagnostics:", self.review_group))
        review_layout.addWidget(self.diagnostics_list)
        review_layout.addWidget(self.provenance_label)
        review_layout.addWidget(self.reviewed_checkbox)
        review_layout.addLayout(action_row)
        review_layout.addLayout(validation_row)

        # --- assembly ---------------------------------------------------------
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(self.banner)
        layout.addWidget(self.transcript, stretch=2)
        layout.addWidget(self.prompt_edit)
        layout.addLayout(prompt_row)
        self.technical_toggle = QPushButton("Technical Details", self)
        self.technical_toggle.setCheckable(True)
        self.technical_toggle.setEnabled(False)
        self.technical_details = QPlainTextEdit(self)
        self.technical_details.setReadOnly(True)
        self.technical_details.setAccessibleName("Robot answer technical details")
        self.technical_details.setMaximumHeight(170)
        self.technical_details.hide()
        self.technical_toggle.toggled.connect(self.technical_details.setVisible)
        layout.addWidget(self.technical_toggle)
        layout.addWidget(self.technical_details)
        layout.addWidget(self.review_group, stretch=3)

        # --- actions / shortcuts ---------------------------------------------
        self._plan_action = QAction(self)
        self._plan_action.setShortcut(QKeySequence("Ctrl+Return"))
        self._plan_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        self._plan_action.triggered.connect(lambda _checked=False: self.planRequested.emit())
        self.addAction(self._plan_action)

        self._approve_action = QAction(self)
        self._approve_action.setShortcut(QKeySequence("Ctrl+Shift+Return"))
        self._approve_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        self._approve_action.triggered.connect(lambda _checked=False: self._emit_approve())
        self.addAction(self._approve_action)

        self.plan_button.clicked.connect(self.planRequested.emit)
        self.ask_robot_button.clicked.connect(self.robotQuestionRequested.emit)
        self.clear_button.clicked.connect(self._clear_transcript)
        self.approve_button.clicked.connect(self._emit_approve)
        self.reviewed_checkbox.toggled.connect(self._refresh_approval)
        self.revise_button.clicked.connect(self._revise)

        self._refresh_approval()

    def set_technical_details(self, text: str) -> None:
        self.technical_toggle.setChecked(False)
        self.technical_details.setPlainText(text)
        self.technical_toggle.setEnabled(bool(text))

    # --- transcript ----------------------------------------------------------
    def append_message(self, role: str, text: str, *, persist: bool = True) -> None:
        prefix = ROLE_PREFIX.get(role, f"[{role}]")
        body = str(text)
        if looks_like_reference(body):
            body += "  [link/path displayed as text only — never opened by this app]"
        item = QListWidgetItem(f"{prefix} {body}")
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        self.transcript.addItem(item)
        self.transcript.scrollToBottom()
        if persist:
            self.messageAppended.emit(role, str(text))

    def set_banner(self, text: str) -> None:
        self.banner.setText(text)

    # --- prompt --------------------------------------------------------------
    def prompt_text(self) -> str:
        return self.prompt_edit.toPlainText()

    def clear_prompt(self) -> None:
        self.prompt_edit.clear()

    def focus_prompt(self) -> None:
        self.prompt_edit.setFocus()

    # --- planning state ------------------------------------------------------
    def set_busy(self, busy: bool) -> None:
        """Disable all plan/build controls while a port call is in flight."""
        self._busy = busy
        self.plan_button.setEnabled(not busy)
        self.ask_robot_button.setEnabled(not busy)
        self.prompt_edit.setEnabled(not busy)
        self._refresh_approval()

    def show_plan(self, plan: PlanResult) -> None:
        self._plan = plan
        self.reviewed_checkbox.setChecked(False)
        self.plan_status_label.setText(plan_status_label(plan.status))
        self._render_outline(plan)
        self._render_diagnostics(plan)
        provenance = ", ".join(plan.provenance) if plan.provenance else "none"
        self.provenance_label.setText(f"Provenance: {provenance}")
        self.revise_button.setEnabled(True)
        self._refresh_approval()

    def clear_plan(self) -> None:
        self._plan = None
        self.reviewed_checkbox.setChecked(False)
        self.reviewed_checkbox.setEnabled(False)
        self.plan_status_label.setText("No plan yet — submit a prompt to plan.")
        self.outline.clear()
        self.diagnostics_list.clear()
        self.provenance_label.setText("Provenance: none")
        self.revise_button.setEnabled(False)
        self._refresh_approval()

    def current_plan(self) -> PlanResult | None:
        return self._plan

    def approval_confirmed(self) -> bool:
        return self.reviewed_checkbox.isChecked()

    def can_approve(self) -> bool:
        return (
            self._plan is not None
            and self._plan.status == "valid"
            and self._plan.spec is not None
            and self.reviewed_checkbox.isChecked()
            and not self._busy
        )

    # --- internals -----------------------------------------------------------
    def _emit_approve(self) -> None:
        if self.can_approve():
            self.approveRequested.emit()

    def _revise(self) -> None:
        self.reviewed_checkbox.setChecked(False)
        self._refresh_approval()
        self.reviseRequested.emit()

    def _refresh_approval(self) -> None:
        plan = self._plan
        has_valid_plan = plan is not None and plan.status == "valid" and plan.spec is not None
        self.reviewed_checkbox.setEnabled(has_valid_plan and not self._busy)
        self.approve_button.setEnabled(self.can_approve())
        self.validate_button.setEnabled(self._plan is not None and self._plan.spec is not None and not self._busy)
        self.native_button.setEnabled(self.can_approve())

    def _clear_transcript(self) -> None:
        self.transcript.clear()

    def _render_outline(self, plan: PlanResult) -> None:
        self.outline.clear()
        spec = plan.spec
        if not isinstance(spec, dict):
            root = QTreeWidgetItem(self.outline, ["No candidate spec", str(plan.status)])
            root.setDisabled(True)
            return
        vi = spec.get("vi") or {}
        QTreeWidgetItem(
            self.outline,
            ["VI", f"{vi.get('name', '?')} · target={vi.get('target', '?')}"],
        )
        for section, key in (
            ("Controls", "controls"),
            ("Indicators", "indicators"),
            ("Nodes", "nodes"),
            ("Connections", "connections"),
        ):
            entries = spec.get(key) or []
            section_item = QTreeWidgetItem(self.outline, [section, f"{len(entries)}"])
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                if key in ("controls", "indicators"):
                    detail = f"{entry.get('name', '?')} ({entry.get('data_type', '?')})"
                    QTreeWidgetItem(section_item, [str(entry.get("id", "?")), detail])
                elif key == "nodes":
                    QTreeWidgetItem(
                        section_item, [str(entry.get("id", "?")), str(entry.get("key", "?"))]
                    )
                else:
                    QTreeWidgetItem(
                        section_item, [str(entry.get("from", "?")), str(entry.get("to", "?"))]
                    )
            section_item.setExpanded(True)
        self.outline.expandToDepth(0)

    def _render_diagnostics(self, plan: PlanResult) -> None:
        self.diagnostics_list.clear()
        messages = plan.diagnostics or ("(no diagnostics reported)",)
        for message in messages:
            self.diagnostics_list.addItem(QListWidgetItem(str(message)))
