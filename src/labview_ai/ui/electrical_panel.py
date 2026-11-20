"""Proposed electrical allocations, local review records and cited estimates."""

import json
from dataclasses import asdict, fields
from hashlib import sha256

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.electrical import (
    DOMAINS,
    ENCODER_ROUTES,
    MAX_PLAN_ROWS,
    MD2,
    RAILS,
    SLOTS,
    VNH_GUIDE,
    Connection,
    Driver,
    ElectricalPlan,
    Motor,
    Rail,
    review_plan,
)
from labview_ai.robot.pinout import MD2_GUIDE, NI_GUIDE

SETTINGS_KEY = "electrical_engineering/v1"
_TABLES = {
    "drivers": (
        Driver,
        (
            "Board ID",
            "Exact model",
            "Revision",
            "MXP side",
            "Channels",
            "Min V",
            "Max V",
            "Cont. A/ch",
            "Board evidence",
        ),
    ),
    "motors": (
        Motor,
        (
            "Wheel",
            "Motor label",
            "Board ID",
            "Channel",
            "Control DIO",
            "Encoder route",
            "Rail",
            "Forward convention",
            "Rated V",
            "Running A",
            "Stall A",
            "Motor evidence",
            "Review",
        ),
    ),
    "rails": (
        Rail,
        (
            "Rail",
            "Supply label",
            "Nominal V",
            "Min V",
            "Max V",
            "Limit A",
            "Logic load A",
            "Supply/load evidence",
        ),
    ),
    "connections": (
        Connection,
        (
            "Source component",
            "Source pin",
            "Destination component",
            "Destination pin",
            "Function",
            "Source domain",
            "Destination domain",
            "Source V",
            "Dest. min V",
            "Dest. max V",
            "Evidence",
            "Review",
        ),
    ),
}


def _label(text=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    return widget


def _table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.horizontalHeader().setStretchLastSection(True)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    return table


def _records(payload, model, fixed=()):
    rows = payload if isinstance(payload, list) else []
    records = [
        model(
            **{
                field.name: row.get(field.name, "")[:320]
                if isinstance(row.get(field.name), str)
                else ""
                for field in fields(model)
            }
        )
        for row in rows[:MAX_PLAN_ROWS]
        if isinstance(row, dict)
    ]
    if fixed:
        identity = fields(model)[0].name
        by_key = {getattr(record, identity): record for record in records}
        return [by_key.get(key, model(key)) for key in fixed]
    return records


class ElectricalPanel(QWidget):
    def __init__(self, settings, components, reservations, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.reservations = reservations
        self._restoring = True
        self._receipt = {}
        layout = QVBoxLayout(self)
        title = _label("Robot Electrical Engineering Center")
        title.setObjectName("app_title")
        layout.addWidget(title)
        self.status = _label()
        layout.addWidget(self.status)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        for name, (_, headers) in _TABLES.items():
            table = _table(headers)
            table.setAccessibleName(name.capitalize() + " electrical plan")
            setattr(self, name, table)
            table.itemChanged.connect(self._edited)

        self._allocation_page()
        self._power_page()
        self._wiring_page()
        self._inventory_page(components)
        self._review_page()

        buttons = QHBoxLayout()
        self.review_button = QPushButton("Review proposed plan")
        self.review_button.clicked.connect(self._open_review)
        self.save_button = QPushButton("Save electrical plan")
        self.save_button.clicked.connect(self._save)
        self.notice = _label()
        for widget in (self.review_button, self.save_button, self.notice):
            buttons.addWidget(widget)
        buttons.addStretch()
        layout.addLayout(buttons)
        self._load()
        self._restoring = False
        self.refresh_review()

    def _page(self, title, note):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_label(note))
        self.tabs.addTab(page, title)
        return page, layout

    def _allocation_page(self):
        _, layout = self._page(
            "Motor allocation",
            "Use the labels from Driver boards and zero-based channels. Select rail “motor”. "
            "Leave Control DIO blank for the MD2 reference (PWM, enable, direction). "
            "For another board enter comma-separated connector/signals. "
            f"Encoder routes: “MD2 channel”, {', '.join(ENCODER_ROUTES)}.",
        )
        layout.addWidget(self.motors, 1)
        _, layout = self._page(
            "Driver boards",
            "Use one row per physical board. Enter revision-specific limits and evidence. "
            f'Use "{MD2}" to show its reference mappings.',
        )
        self.add_driver_button = self._row_buttons(layout, "drivers", "driver")
        layout.addWidget(self.drivers, 1)

    def _power_page(self):
        _, layout = self._page(
            "Supply budget",
            "Record cited DC limits for the motor and logic supplies separately. Running current "
            "is the entered operating scenario. The stall sum models simultaneous motor stall. "
            "Logic load should include all loads on that rail; drive estimates exclude lift and servo loads.",
        )
        layout.addWidget(self.rails, 1)
        self.power_summary = _label()
        layout.addWidget(self.power_summary)
        layout.addWidget(
            _label(
                "Before physical review, document battery chemistry, capacity, charger, polarity, "
                "ground/return paths, harness lengths and connector/wire ratings, overcurrent protection, "
                "and an independent safe-stop and disconnect. The budget uses entered values and "
                "does not size wire, fuses, switches or batteries."
            )
        )

    def _wiring_page(self):
        _, layout = self._page(
            "Wiring map",
            "Record proposed endpoints and cited limits for each connection. Use myRIO-1900 "
            "with connector/signal (for example MXP A/DIO8), or enter a registered board ID. "
            "Domain values: " + ", ".join(DOMAINS) + ". Every row remains a draft.",
        )
        self._row_buttons(layout, "connections", "connection")
        layout.addWidget(self.connections, 1)

    def _inventory_page(self, components):
        _, layout = self._page(
            "Inventory and sources",
            "Inventory evidence describes the project. Use the board labels and matched sources "
            "to document actual revisions and quantities.",
        )
        table = _table(("Project component", "Inventory evidence", "Open verification"))
        keys = (
            "myrio",
            "drive_motors",
            "md2",
            "vnh5019",
            "power_12v",
            "encoder_set",
            "imu_navx",
            "ultrasonic",
            "infrared",
            "webcam",
            "upright_frame",
            "gripper",
        )
        for key in keys:
            if record := components.get(key):
                row = table.rowCount()
                table.insertRow(row)
                for col, value in enumerate(
                    (
                        record["name"],
                        record["state"].replace("_", " "),
                        record["model_status"].replace("_", " "),
                    )
                ):
                    self._put(table, row, col, value, readonly=True)
        layout.addWidget(table, 1)
        table.resizeColumnsToContents()
        limits = _label(
            "MXP-MD2 reference: two channels, J7 motor input 8–16 V DC, and separate servo power "
            "on J8. Confirm the exact board and thermal limits. The VNH5019A-E datasheet describes "
            "an IC and cannot establish a carrier board’s operating limits or channel count. NI "
            "documents nominal 3.3 V DIO output and 3.3/5 V compatible DIO inputs."
        )
        layout.addWidget(limits)
        links = QLabel()
        links.setTextFormat(Qt.TextFormat.RichText)
        links.setOpenExternalLinks(True)
        links.setText(
            f'<a href="{MD2_GUIDE}">Team MXP-MD2 reference</a> · '
            f'<a href="{NI_GUIDE}">NI myRIO-1900 specifications</a> · '
            f'<a href="{VNH_GUIDE}">ST VNH5019A-E IC datasheet</a>'
        )
        layout.addWidget(links)

    def _review_page(self):
        self.review_page, layout = self._page(
            "Plan review",
            "Checks run on this draft and the current Sensor Diagnostics reservations. "
            "A desk review records who reviewed the proposal. Physical verification is a separate step.",
        )
        self.findings = QPlainTextEdit()
        self.findings.setReadOnly(True)
        self.findings.setAccessibleName("Electrical findings and pin ownership")
        layout.addWidget(self.findings, 1)
        actions = QHBoxLayout()
        self.reviewer = QLineEdit()
        self.reviewer.setMaxLength(100)
        self.reviewer.setPlaceholderText("Reviewer")
        self.review_record_button = QPushButton("Record desk review")
        self.review_record_button.clicked.connect(self._record_review)
        actions.addWidget(self.reviewer, 1)
        actions.addWidget(self.review_record_button)
        layout.addLayout(actions)

    def _row_buttons(self, layout, name, singular):
        actions = QHBoxLayout()
        add = QPushButton(f"Add {singular}")
        remove = QPushButton(f"Remove selected {singular}")
        add.clicked.connect(lambda: self._add(name))
        remove.clicked.connect(lambda: self._remove(name))
        actions.addWidget(add)
        actions.addWidget(remove)
        actions.addStretch()
        layout.addLayout(actions)
        return add

    @staticmethod
    def _put(table, row, col, text, *, readonly=False):
        item = QTableWidgetItem(text)
        if readonly:
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        table.setItem(row, col, item)

    def _add(self, name, record=None):
        table = getattr(self, name)
        if table.rowCount() >= MAX_PLAN_ROWS:
            self.notice.setText(f"Up to {MAX_PLAN_ROWS} rows can be saved in this table.")
            return
        model, _ = _TABLES[name]
        row = table.rowCount()
        table.blockSignals(True)
        try:
            table.insertRow(row)
            for col, value in enumerate(vars(record or model()).values()):
                self._put(table, row, col, value, readonly=name in {"motors", "rails"} and col == 0)
        finally:
            table.blockSignals(False)
        self._edited()

    def _remove(self, name):
        table = getattr(self, name)
        for row in sorted(
            (index.row() for index in table.selectionModel().selectedRows()), reverse=True
        ):
            table.removeRow(row)
        self._edited()

    def _plan(self):
        records = {}
        for name, (model, _) in _TABLES.items():
            table = getattr(self, name)
            n = len(fields(model))
            records[name] = tuple(
                model(*(table.item(row, col).text().strip()[:320] for col in range(n)))
                for row in range(table.rowCount())
            )
        return ElectricalPlan(**records)

    def motor_identities(self):
        """Share current planning labels with the mechanical workspace."""
        return {
            self.motors.item(row, 0).text(): self.motors.item(row, 1).text().strip()
            for row in range(self.motors.rowCount())
        }

    def _load(self):
        data = {}
        if self.settings is not None:
            try:
                saved = json.loads(self.settings.value(SETTINGS_KEY, "{}"))
                if isinstance(saved, dict):
                    data = saved
            except (ValueError, TypeError):
                self.notice.setText("Saved electrical plan could not be read.")
        review = data.get("review")
        if isinstance(review, dict):
            self._receipt = review
        for name, (model, _) in _TABLES.items():
            fixed = {"motors": SLOTS, "rails": RAILS}.get(name, ())
            for record in _records(data.get(name), model, fixed):
                self._add(name, record)

    def _edited(self, *_):
        if not self._restoring:
            self._receipt = {}
            self.notice.setText("Plan edited. Save to keep these changes.")
            self.refresh_review()

    def _open_review(self):
        self.refresh_review()
        self.tabs.setCurrentWidget(self.review_page)

    def refresh_review(self):
        plan, reservations = self._plan(), self.reservations()
        encoded = json.dumps([asdict(plan), reservations], sort_keys=True).encode("utf-8")
        self._fingerprint = sha256(encoded).hexdigest()
        self.report = review_plan(plan, reservations)
        if self._receipt.get("fingerprint") != self._fingerprint or self.report.findings:
            self._receipt = {}
        name = self._receipt.get("reviewer", "")
        desk = (
            f"Desk reviewed by {name}" if isinstance(name, str) and name else "Desk review pending"
        )
        self.status.setText(
            f"{self.report.assigned_channels}/4 distinct documented channel assignments"
            f"  ·  {desk}  ·  Physical verification pending"
        )
        ownership = [
            f"{pin} · {', '.join(owners)}" for pin, owners in self.report.resources.items()
        ]
        notes = list(self.report.findings) or ["No conflicts found within the entered data."]
        if self.report.motors:
            notes.extend(("", "Motor allocations", *self.report.motors))
        if ownership:
            notes.extend(("", "Pin and connector reservations", *ownership))
        self.findings.setPlainText("\n".join(notes))
        self.review_record_button.setEnabled(not self.report.findings)
        for table, model, states in (
            (self.motors, Motor, self.report.motor_states),
            (self.connections, Connection, self.report.connections),
        ):
            table.blockSignals(True)
            try:
                for row, state in enumerate(states):
                    self._put(table, row, len(fields(model)), state, readonly=True)
            finally:
                table.blockSignals(False)
        estimates = []
        for budget in self.report.budgets:
            if budget.running_a is None:
                estimates.append(f"{budget.rail.title()} · insufficient cited values")
                continue
            estimate = f"{budget.rail.title()} · {budget.running_a:.3g} A and {budget.running_w:.3g} W at nominal supply"
            if budget.stall_a is not None:
                estimate += f" · simultaneous stall scenario {budget.stall_a:.3g} A"
            estimates.append(estimate)
        self.power_summary.setText("\n".join(estimates))

    def _record_review(self):
        self.refresh_review()
        name = self.reviewer.text().strip()
        if self.report.findings or not name:
            self.notice.setText("Resolve findings and enter the desk reviewer.")
            return
        self._receipt = {"reviewer": name, "fingerprint": self._fingerprint}
        self.refresh_review()
        self.notice.setText("Desk review recorded in the draft. Save to keep it.")

    def _save(self):
        self.refresh_review()
        if self.settings is None:
            self.notice.setText("Local settings are unavailable.")
            return
        self.settings.setValue(
            SETTINGS_KEY, json.dumps({**asdict(self._plan()), "review": self._receipt})
        )
        self.settings.sync()
        if self.settings.status() == self.settings.Status.NoError:
            self.notice.setText("Saved the proposed electrical plan locally.")
        else:
            self.notice.setText("Could not save local settings.")
