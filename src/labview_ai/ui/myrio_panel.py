"""Read-only myRIO connection workspace."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.myrio import (
    USB_ADDRESS,
    check_compatibility,
    inspect_host,
    probe_target,
    redacted_report,
    usb_candidate,
)
from labview_ai.ui.workers import FunctionJob


def _label(text=""):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


class MyRIOPanel(QWidget):
    def __init__(self, pool, parent=None):
        super().__init__(parent)
        self.pool = pool
        self.probe = probe_target
        self.result = self.host = None
        self._handler = None
        self._usb = None
        layout = QVBoxLayout(self)
        heading = _label("NI myRIO-1900 Connection Center")
        heading.setObjectName("app_title")
        layout.addWidget(heading)
        layout.addWidget(
            _label(
                "Read-only. Detect checks this PC’s USBLAN adapter. Test Connection sends "
                "a single NI diagnostic request to the known private IPv4 address you enter."
            )
        )

        fields = QGroupBox("Connection evidence")
        form = QFormLayout(fields)
        self.address = QLineEdit()
        self.address.setMaxLength(32)
        self.address.setPlaceholderText("Known private IPv4 address")
        self.address.textChanged.connect(self._address_changed)
        form.addRow("Target address", self.address)
        self.connection = _label("Not tested")
        self.identity = _label("Unconfirmed")
        self.checked = _label("—")
        self.last_success = _label("—")
        form.addRow("Connection", self.connection)
        form.addRow("Device name", self.identity)
        form.addRow("Most recent test (UTC)", self.checked)
        form.addRow("Last successful test (UTC)", self.last_success)
        layout.addWidget(fields)

        actions = QHBoxLayout()
        self.detect_button = QPushButton("Detect myRIO")
        self.detect_button.clicked.connect(self._detect)
        self.test_button = QPushButton("Test Connection")
        self.test_button.setObjectName("primary")
        self.test_button.clicked.connect(self._test)
        self.software_button = QPushButton("Check NI Software")
        self.software_button.clicked.connect(self._software)
        self.details_button = QPushButton("View Device Information")
        self.details_button.setCheckable(True)
        self.export_button = QPushButton("Export Diagnostics")
        self.export_button.clicked.connect(self._export)
        for control in (
            self.detect_button,
            self.test_button,
            self.software_button,
            self.details_button,
            self.export_button,
        ):
            actions.addWidget(control)
        layout.addLayout(actions)
        self.details = _label(
            "Run a connection test to see available model, firmware and OS properties."
        )
        self.details.hide()
        self.details_button.toggled.connect(self.details.setVisible)
        layout.addWidget(self.details)
        self.software = _label("Host software has not been checked.")
        layout.addWidget(self.software)
        self.note = _label("Ready.")
        layout.addWidget(self.note)
        layout.addWidget(
            _label(
                "NI MAX verification: open NI MAX and inspect Remote Systems for your controller. "
                "Compare its displayed model and address. MAX visibility is a separate manual check."
            )
        )
        layout.addStretch()

    def _clear_observation(self, *_):
        self.result = None
        self.connection.setText("Not tested at the selected address")
        self.identity.setText("Unconfirmed")
        self.checked.setText("—")
        self.details.setText("Run a connection test for current device information.")

    def _address_changed(self):
        self._clear_observation()
        self.last_success.setText("—")

    def _busy(self, active):
        for control in (
            self.address,
            self.detect_button,
            self.test_button,
            self.software_button,
            self.export_button,
        ):
            control.setEnabled(not active)

    def _run(self, operation, handler, message):
        if self._handler is not None:
            return
        self._handler = handler
        self._busy(True)
        self.note.setText(message)
        job = FunctionJob(operation, label="Read-only myRIO diagnostics")
        job.signals.succeeded.connect(self._finished)
        job.signals.failed.connect(self._failed)
        self.pool.start(job)

    def _finished(self, result):
        handler, self._handler = self._handler, None
        self._busy(False)
        if handler:
            handler(result)

    def _failed(self, _summary, _detail):
        self._handler = None
        self._busy(False)
        self.note.setText("The diagnostic could not run. Check Windows, the NI runtime and NI MAX.")

    def _detect(self):
        self._clear_observation()
        self._run(usb_candidate, self._detected, "Checking the local NI USBLAN adapter…")

    def _detected(self, observed):
        self._usb = observed
        if observed is True:
            if not self.address.text().strip():
                self.address.setText(USB_ADDRESS)
            self.note.setText(
                f"NI USBLAN is up on the expected subnet. NI’s default USB target is {USB_ADDRESS}. "
                "Select Test Connection to identify it."
            )
        elif observed is False:
            self.note.setText(
                "No active NI USBLAN adapter on the expected subnet. For Ethernet, use the known address from NI MAX."
            )
        else:
            self.note.setText(
                "Local USB detection is unavailable. Check the adapter in Windows and the target in NI MAX."
            )

    def _test(self):
        self._clear_observation()
        address = self.address.text()
        self._run(
            lambda: self.probe(address),
            self._tested,
            "Reading NI identity from the selected target…",
        )

    def _tested(self, result):
        self.result = result
        responses = {
            "responded": "Responded at test time",
            "unsupported": "Responded · different model",
            "unverified_identity": "Response did not verify a model",
            "disconnected": "Disconnected / unreachable at test time",
            "timeout": "Disconnected / no response before timeout",
            "invalid_address": "Invalid address",
            "missing_runtime": "NI runtime unavailable",
            "authentication_required": "Diagnostic permissions required",
        }
        self.connection.setText(responses.get(result.state, "Communication failed"))
        self.identity.setText(result.model or "Unconfirmed")
        self.checked.setText(result.tested_at)
        self.note.setText(result.message)
        if result.state == "responded":
            self.last_success.setText(result.tested_at)
        self.details.setText(
            f"Model: {result.model or 'Unavailable'}\nFirmware: {result.firmware or 'Unavailable'}\n"
            f"Target OS: {result.os_name or 'Unavailable'} {result.os_version}\n"
            "Source: NI System Configuration properties from this test. No continuous monitoring."
        )

    def _software(self):
        self._run(inspect_host, self._software_checked, "Checking locally installed NI software…")

    def _software_checked(self, host):
        self.host = host
        status = {
            "incompatible": "Observed bitness or toolkit year conflicts with the project’s 2019 baseline.",
            "not_confirmed": "LabVIEW 2019 or the matching toolkit could not be confirmed in standard locations.",
            "incomplete": "2019 host components found. Real-Time or target support could not be confirmed.",
            "host_checks_match": "Observed host components match the LabVIEW 2019 32-bit checklist.",
        }[check_compatibility(host)]
        bits = ", ".join(f"{value}-bit" for value in host.labview_2019) or "not confirmed"
        years = ", ".join(map(str, host.toolkits)) or "not confirmed"

        def availability(value):
            return "observed" if value else "not confirmed"

        self.software.setText(
            f"{status}\nLabVIEW 2019 executable: {bits} · myRIO toolkit packages: {years}\n"
            f"Real-Time 2019: {availability(host.realtime_2019)} · 2019 myRIO target support: "
            f"{availability(host.target_support)} · CompactRIO/NI-RIO: {availability(host.rio_driver)}\n"
            f"NI MAX: {availability(host.ni_max)} · NI System Configuration runtime: "
            f"{availability(host.system_configuration)}\n"
            "Local checks do not verify licensing, target software sets, or NI MAX target visibility."
        )
        self.note.setText("Local NI software check finished.")

    def _export(self):
        filename, _ = QFileDialog.getSaveFileName(
            self, "Export redacted diagnostics", "myrio-diagnostics.json", "JSON (*.json)"
        )
        if filename:
            try:
                report = redacted_report(self.result, self.host)
                report["local_usblan_candidate"] = self._usb
                Path(filename).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            except OSError:
                self.note.setText("Export failed. Select a writable location.")
            else:
                self.note.setText(
                    "Exported a redacted report without addresses, device strings, or credentials."
                )
