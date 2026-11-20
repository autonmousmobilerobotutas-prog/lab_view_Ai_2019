"""Right pane: build status, validation ladder, artifacts and error details.

Every state shown here comes from the shared contracts (``PlanResult``,
``BuildResult``). The pane never invents success: ``MOCK_ONLY`` is rendered
with its full "no .vi was created" explanation and never advances the
validation ladder.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from labview_ai.contracts import BuildResult
from labview_ai.ui.states import (
    CANCEL_EXPLANATION,
    MOCK_ONLY_EXPLANATION,
    VALIDATION_LADDER,
    build_state_label,
    plan_status_label,
    target_support_note,
    validation_label,
)


class BuildPanel(QWidget):
    """Build & verification status pane."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAccessibleName("Build and verification status")

        # --- target -----------------------------------------------------------
        target_box = QGroupBox("Target", self)
        self.target_value = QLabel("host", target_box)
        self.target_value.setAccessibleName("Selected target")
        self.target_note = QLabel(target_box)
        self.target_note.setWordWrap(True)
        self.target_note.setAccessibleName("Target support note")
        target_layout = QVBoxLayout(target_box)
        target_layout.addWidget(self.target_value)
        target_layout.addWidget(self.target_note)
        native_note = QLabel("Native build unavailable · LabVIEW M0 proof pending", target_box)
        native_note.setWordWrap(True)
        target_layout.addWidget(native_note)

        # --- status -----------------------------------------------------------
        status_box = QGroupBox("Status", self)
        self.plan_status_value = QLabel("No plan submitted", status_box)
        self.plan_status_value.setWordWrap(True)
        self.plan_status_value.setAccessibleName("Plan status value")
        self.approval_value = QLabel("Not approved", status_box)
        self.approval_value.setWordWrap(True)
        self.approval_value.setAccessibleName("Approval state")
        self.build_state_value = QLabel("IDLE — nothing requested", status_box)
        self.build_state_value.setWordWrap(True)
        self.build_state_value.setAccessibleName("Build state")
        self.validation_value = QLabel("NONE — no native evidence yet", status_box)
        self.validation_value.setWordWrap(True)
        self.validation_value.setAccessibleName("Validation level")
        self.job_value = QLabel("no job", status_box)
        self.job_value.setWordWrap(True)
        self.job_value.setAccessibleName("Job id")

        status_layout = QFormLayout(status_box)
        status_layout.setHorizontalSpacing(8)
        status_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        status_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        status_layout.addRow("Plan:", self.plan_status_value)
        status_layout.addRow("Approval:", self.approval_value)
        status_layout.addRow("Build:", self.build_state_value)
        status_layout.addRow("Validation:", self.validation_value)
        status_layout.addRow("Job:", self.job_value)

        # --- validation ladder ------------------------------------------------
        ladder_box = QGroupBox("Validation ladder (evidence-based)", self)
        self.ladder = QTreeWidget(ladder_box)
        self.ladder.setHeaderLabels(["Level", "Evidence"])
        self.ladder.setAccessibleName("Validation ladder")
        self.ladder.setAccessibleDescription(
            "Seven validation levels. MOCK_ONLY never advances this ladder."
        )
        self.ladder.setRootIsDecorated(False)
        ladder_layout = QVBoxLayout(ladder_box)
        ladder_layout.addWidget(self.ladder)

        # --- artifacts --------------------------------------------------------
        artifact_box = QGroupBox("Artifacts", self)
        self.artifacts = QListWidget(artifact_box)
        self.artifacts.setAccessibleName("Build artifacts")
        self.artifacts.setAccessibleDescription(
            "File paths reported by the builder. Empty for MOCK_ONLY results."
        )
        artifact_layout = QVBoxLayout(artifact_box)
        artifact_layout.addWidget(self.artifacts)

        # --- diagnostics ------------------------------------------------------
        diag_box = QGroupBox("Diagnostics / error details", self)
        self.diagnostics = QPlainTextEdit(diag_box)
        self.diagnostics.setReadOnly(True)
        self.diagnostics.setAccessibleName("Build diagnostics")
        self.diagnostics.setAccessibleDescription(
            "Full text of builder messages and tracebacks. Never hidden behind a colour."
        )
        self.diagnostics.setMinimumHeight(110)
        diag_layout = QVBoxLayout(diag_box)
        diag_layout.addWidget(self.diagnostics)

        # --- actions ----------------------------------------------------------
        self.cancel_button = QPushButton("Request cancel (software only)", self)
        self.cancel_button.setAccessibleName("Cancel request button")
        self.cancel_button.setAccessibleDescription(
            "Ask the background job to stop. This is a software cancellation, "
            "not an emergency stop, and it does not make hardware safe."
        )
        self.cancel_button.setEnabled(False)

        action_row = QHBoxLayout()
        action_row.addWidget(self.cancel_button, stretch=1)
        self.open_vi_button = QPushButton("Open Generated VI", self)
        self.open_vi_button.setToolTip("Available after a native VI has been generated and verified.")
        self.open_vi_button.setEnabled(False)
        self.verification_button = QPushButton("View Verification Result", self)
        verification_row = QHBoxLayout()
        verification_row.addWidget(self.verification_button)
        verification_row.addWidget(self.open_vi_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(target_box)
        layout.addWidget(status_box)
        tabs = QTabWidget(self)
        tabs.addTab(ladder_box, "Evidence")
        tabs.addTab(artifact_box, "Files")
        tabs.addTab(diag_box, "Diagnostics")
        self._tabs = tabs
        self.verification_button.clicked.connect(lambda: tabs.setCurrentIndex(0))
        layout.addWidget(tabs, stretch=1)
        layout.addLayout(action_row)
        layout.addLayout(verification_row)

        self.set_target("host")
        self.reset_ladder("NONE")

    # --- public API ----------------------------------------------------------
    def show_diagnostics(self) -> None:
        self._tabs.setCurrentIndex(2)

    def set_target(self, target: str) -> None:
        self.target_value.setText(target)
        self.target_note.setText(target_support_note(target))

    def set_plan_status(self, status: str | None) -> None:
        self.plan_status_value.setText(
            plan_status_label(status) if status else "No plan submitted"
        )

    def set_approval(self, approved: bool, detail: str = "") -> None:
        if approved:
            text = "APPROVED by reviewer"
            if detail:
                text += f" — {detail}"
        else:
            text = "NOT APPROVED — the builder cannot run without approval"
        self.approval_value.setText(text)

    def set_idle(self) -> None:
        self.build_state_value.setText("IDLE — nothing requested")

    def reset_for_new_plan(self) -> None:
        """A fresh plan supersedes any previous build result display."""
        self.set_idle()
        self.reset_ladder("NONE")
        self.validation_value.setText(validation_label("NONE"))
        self.job_value.setText("no job")
        self.cancel_button.setEnabled(False)
        self.artifacts.clear()
        self.artifacts.addItem(QListWidgetItem("none — nothing built for this plan yet"))

    def set_running(self, kind: str) -> None:
        if kind == "planning":
            self.build_state_value.setText(
                "PLANNING — background worker running; the UI stays responsive"
            )
        else:
            self.build_state_value.setText(
                "BUILDING REQUEST — background worker running (see state on completion)"
            )
        self.cancel_button.setEnabled(True)

    def set_cancel_requested(self) -> None:
        self.build_state_value.setText(
            "CANCEL REQUESTED — waiting for the in-flight call to return. "
            + CANCEL_EXPLANATION
        )

    def set_worker_cancelled(self) -> None:
        self.build_state_value.setText(
            "CANCELLED — the request was abandoned by the software cancellation. "
            + CANCEL_EXPLANATION
        )
        self.cancel_button.setEnabled(False)

    def set_build_result(self, result: BuildResult) -> None:
        self.cancel_button.setEnabled(False)
        self.build_state_value.setText(build_state_label(result.state))
        self.validation_value.setText(validation_label(result.validation_level))
        self.job_value.setText(result.job_id)
        self.reset_ladder(result.validation_level)

        self.artifacts.clear()
        if result.artifacts:
            for path in result.artifacts:
                self.artifacts.addItem(QListWidgetItem(str(path)))
        else:
            self.artifacts.addItem(QListWidgetItem("none — no files were produced"))

        lines: list[str] = []
        if result.state == "mock_only":
            lines.append(MOCK_ONLY_EXPLANATION)
        for diagnostic in result.diagnostics:
            lines.append(str(diagnostic))
        if not lines:
            lines.append("(no diagnostics reported)")
        self.diagnostics.setPlainText("\n".join(lines))

    def set_error(self, summary: str, details: str) -> None:
        self.cancel_button.setEnabled(False)
        self.build_state_value.setText("FAILED — see diagnostics for the exact error")
        self.diagnostics.setPlainText(f"{summary}\n\n{details}".strip())

    def append_diagnostic(self, text: str) -> None:
        current = self.diagnostics.toPlainText()
        self.diagnostics.setPlainText(
            f"{current}\n{text}" if current and current != "(no diagnostics reported)" else text
        )

    def reset_ladder(self, current_level: str) -> None:
        self.ladder.clear()
        current_index = next(
            (i for i, (name, _) in enumerate(VALIDATION_LADDER) if name == current_level),
            0,
        )
        for index, (name, description) in enumerate(VALIDATION_LADDER):
            if index < current_index:
                evidence = "evidenced"
            elif index == current_index:
                evidence = "current"
            else:
                evidence = "not evidenced"
            item = QTreeWidgetItem([name, f"{evidence} — {description}"])
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.ladder.addTopLevelItem(item)
        self.ladder.resizeColumnToContents(0)

    def diagnostics_text(self) -> str:
        return self.diagnostics.toPlainText()

    def build_state_text(self) -> str:
        return self.build_state_value.text()

    def validation_text(self) -> str:
        return self.validation_value.text()
