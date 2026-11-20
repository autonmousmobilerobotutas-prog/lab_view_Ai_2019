"""Desktop sensor simulation and wiring preparation workspace."""

import json
from dataclasses import asdict

from PySide6.QtCore import QIODevice, QSaveFile, Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.sensor_profiles import (
    MD2_RESERVATIONS,
    PROFILES,
    UNSELECTED,
    SensorConfig,
    wiring_review,
)
from labview_ai.robot.sensors import (
    MAX_RATE,
    MIN_RATE,
    DisabledHardware,
    SensorSession,
    SimulatedSensors,
    csv_recording,
)
from labview_ai.ui.sensor_chart import SensorChart

SETTINGS_KEY = "sensor_diagnostics/v1"
RECORDING_LIMIT = 6000


def _label(text=""):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


def _scrolled(contents):
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(contents)
    return scroll


class SensorPanel(QWidget):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.configs, saved_reservations = self._load()
        self.recording = []
        self._recording = False
        self._selected = ""
        self.simulation = SensorSession(SimulatedSensors())
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._sample)
        self.hardware = _label()
        state = SensorSession(DisabledHardware()).start(next(iter(PROFILES)), MIN_RATE)
        if state == "blocked_not_wired":
            self.hardware.setText(
                "Physical sensor verification: BLOCKED — NOT WIRED. Live reads disabled."
            )

        layout = QVBoxLayout(self)
        title = _label("Sensor Diagnostics and Configuration")
        title.setObjectName("app_title")
        layout.addWidget(title)
        layout.addWidget(self.hardware)

        self.inventory = QComboBox()
        for key, profile in PROFILES.items():
            self.inventory.addItem(profile.name, key)
        inventory = QFormLayout()
        inventory.addRow("Sensor inventory", self.inventory)
        layout.addLayout(inventory)
        self.inventory_note = _label()
        layout.addWidget(self.inventory_note)

        tabs = QTabWidget()
        layout.addWidget(tabs, 1)
        tabs.addTab(_scrolled(self._simulation_page()), "Simulation")
        tabs.addTab(_scrolled(self._configuration_page()), "Configuration && Wiring")
        tabs.addTab(_scrolled(self._reservation_page(saved_reservations)), "Pin Reservations")

        self.status = _label()
        layout.addWidget(self.status)
        self.inventory.currentIndexChanged.connect(self._select)
        self.model.textChanged.connect(self._review)
        self.revision.textChanged.connect(self._review)
        self.route.currentIndexChanged.connect(self._review)
        self._select()

    def _simulation_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(QLabel("Simulation rate"))
        self.rate = QSpinBox()
        self.rate.setRange(MIN_RATE, MAX_RATE)
        self.rate.setSuffix(" Hz")
        row.addWidget(self.rate)
        self.simulate_button = QPushButton("Start simulation")
        self.simulate_button.clicked.connect(self._toggle_simulation)
        self.simulate_button.setObjectName("primary")
        row.addWidget(self.simulate_button)
        chart_label = QLabel("Chart signal")
        self.channel = QComboBox()
        self.channel.currentIndexChanged.connect(self._chart_channel)
        chart_label.setBuddy(self.channel)
        row.addWidget(chart_label)
        row.addWidget(self.channel)
        row.addStretch()
        layout.addLayout(row)
        self.readings = _label()
        layout.addWidget(self.readings)
        actions = QHBoxLayout()
        self.record_button = QPushButton("Start recording")
        self.record_button.clicked.connect(self._toggle_record)
        self.export_button = QPushButton("Export CSV")
        self.export_button.clicked.connect(self._export)
        for button in (self.record_button, self.export_button):
            button.setEnabled(False)
            actions.addWidget(button)
        self.record_count = _label("0 recorded samples")
        actions.addWidget(self.record_count, 1)
        layout.addLayout(actions)
        self.chart = SensorChart()
        layout.addWidget(self.chart, 1)
        return page

    def _configuration_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.model = QLineEdit()
        self.model.setMaxLength(100)
        self.model.setPlaceholderText("Unknown · enter the physical label when available")
        self.revision = QLineEdit()
        self.revision.setMaxLength(80)
        self.revision.setPlaceholderText("Unknown · check the label or PCB")
        self.route = QComboBox()
        form.addRow("Model", self.model)
        form.addRow("Revision", self.revision)
        form.addRow("Proposed route", self.route)
        layout.addLayout(form)
        self.review = _label()
        self.details = _label()
        self.sources = QLabel()
        self.sources.setWordWrap(True)
        self.sources.setTextFormat(Qt.TextFormat.RichText)
        self.sources.setOpenExternalLinks(True)
        self.save_button = QPushButton("Save sensor configuration")
        self.save_button.clicked.connect(self._save)
        for widget in (self.review, self.details, self.sources, self.save_button):
            layout.addWidget(widget)
        layout.addStretch()
        return page

    def _reservation_page(self, saved):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(
            _label(
                "Record owners from your planning notes. MD2 reference choices describe logical usage. "
                "Confirm the actual board, MXP side and jumper state before connecting anything."
            )
        )
        form = QFormLayout()
        self.reservation_checks = {}
        for label in ("MXP A", "MXP B"):
            inputs = QWidget()
            column = QVBoxLayout(inputs)
            for owner in ("Entire connector in use", *MD2_RESERVATIONS):
                checkbox = QCheckBox(owner)
                key = f"{label}/{owner}"
                checkbox.setChecked(key in saved)
                checkbox.toggled.connect(self._review)
                self.reservation_checks[key] = checkbox
                column.addWidget(checkbox)
            form.addRow(label, inputs)
        layout.addLayout(form)
        button = QPushButton("Save pin reservations")
        button.clicked.connect(self._save)
        layout.addWidget(button)
        layout.addStretch()
        return page

    def _load(self):
        if self.settings is None:
            return {}, []
        try:
            data = json.loads(self.settings.value(SETTINGS_KEY, "{}"))
            configs = {}
            for key, entry in data.get("sensors", {}).items():
                if key not in PROFILES or not isinstance(entry, dict):
                    continue
                model, revision, route, rate = (
                    entry.get("model"),
                    entry.get("revision"),
                    entry.get("route"),
                    entry.get("rate"),
                )
                configs[key] = SensorConfig(
                    model[:100] if isinstance(model, str) else "",
                    revision[:80] if isinstance(revision, str) else "",
                    route
                    if isinstance(route, str) and route in PROFILES[key].routes
                    else UNSELECTED,
                    rate if type(rate) is int and MIN_RATE <= rate <= MAX_RATE else 5,
                )
            reservations = data.get("reservations", [])
            return configs, reservations if isinstance(reservations, list) else []
        except (ValueError, TypeError, AttributeError):
            return {}, []

    def _current_config(self):
        return SensorConfig(
            self.model.text().strip(),
            self.revision.text().strip(),
            self.route.currentText(),
            self.rate.value(),
        )

    def _select(self, *_):
        if self._selected:
            self.configs[self._selected] = self._current_config()
        self.stop_simulation()
        self._selected = self.inventory.currentData()
        profile = PROFILES[self._selected]
        config = self.configs.get(self._selected, SensorConfig())
        self.inventory_note.setText(profile.inventory)
        self.model.setText(config.model)
        self.revision.setText(config.revision)
        self.route.clear()
        self.route.addItems([UNSELECTED, *profile.routes])
        self.route.setCurrentText(config.route)
        self.rate.setValue(config.rate)
        self.readings.setText("SIMULATED · awaiting samples")
        self.chart.samples.clear()
        self.channel.clear()
        for channel, unit in profile.channels:
            self.channel.addItem(f"{channel} ({unit})", (channel, unit))
        self._chart_channel()
        self.details.setText(
            f"Interface · {profile.interface}\n\n"
            f"Pinout and supply · {profile.specification}\n\n"
            f"LabVIEW and drivers · {profile.software}\n\n"
            f"Calibration · Unverified on hardware. {profile.calibration}\n\n"
            "Wiring checklist · Isolate actuator power. Record the exact label and revision, "
            "verify pin functions, ground reference, polarity, voltage and current limits against "
            "the matching datasheets, then confirm connector ownership.\n\n"
            f"Troubleshooting and safe preparation · {profile.preparation}"
        )
        self.sources.setText(
            " · ".join(f'<a href="{url}">{title}</a>' for title, url in profile.sources)
        )
        self.status.setText("")
        self._review()

    def _review(self, *_):
        if not self._selected:
            return
        existing = {}
        for key, checkbox in self.reservation_checks.items():
            if checkbox.isChecked():
                port, owner = key.split("/", 1)
                signals = MD2_RESERVATIONS.get(owner)
                if signals is None:
                    signals = tuple(
                        resource.split("/", 1)[1]
                        for profile in PROFILES.values()
                        for resources in profile.routes.values()
                        for resource in resources
                        if resource.startswith(f"{port}/")
                    )
                for signal in signals:
                    resource = f"{port}/{signal}"
                    owners = existing.setdefault(resource, [])
                    if owner not in owners:
                        owners.append(owner)
        findings = wiring_review(
            self._selected,
            self._current_config(),
            {resource: ", ".join(owners) for resource, owners in existing.items()},
            self.configs,
        )
        self.review.setText("\n".join(findings))

    def _save(self):
        self.configs[self._selected] = self._current_config()
        if self.settings is None:
            self.status.setText("Local settings are unavailable.")
            return
        self.settings.setValue(
            SETTINGS_KEY,
            json.dumps(
                {
                    "sensors": {key: asdict(config) for key, config in self.configs.items()},
                    "reservations": [
                        key
                        for key, checkbox in self.reservation_checks.items()
                        if checkbox.isChecked()
                    ],
                }
            ),
        )
        self.settings.sync()
        if self.settings.status() == self.settings.Status.NoError:
            self.status.setText("Saved local sensor configurations and reservations.")
        else:
            self.status.setText("Could not save local settings.")

    def _chart_channel(self, *_):
        data = self.channel.currentData()
        if data:
            self.chart.channel, self.chart.unit = data
            self.chart.update()

    def _toggle_simulation(self):
        if self.timer.isActive():
            self.stop_simulation()
            self.readings.setText("SIMULATED · paused. See the chart for the last samples.")
            self.status.setText("Simulation stopped. Plotted readings are historical.")
            return
        if self.simulation.start(self._selected, self.rate.value()) != "ready":
            self.status.setText(f"Simulation unavailable · {self.simulation.status}")
            return
        self.chart.samples.clear()
        self.rate.setEnabled(False)
        self.record_button.setEnabled(True)
        self.simulate_button.setText("Stop simulation")
        self.status.setText("SIMULATED · running")
        self._sample()
        self.timer.start(round(1000 / self.rate.value()))

    def stop_simulation(self):
        self.timer.stop()
        self._recording = False
        self.rate.setEnabled(True)
        self.record_button.setEnabled(False)
        self.record_button.setText("Start new recording" if self.recording else "Start recording")
        self.simulate_button.setText("Start simulation")

    def _toggle_record(self):
        if not self.timer.isActive():
            return
        self._recording = not self._recording
        if self._recording:
            self.recording.clear()
            self.record_count.setText("0 recorded samples")
            self.export_button.setEnabled(False)
        self.record_button.setText("Stop recording" if self._recording else "Start new recording")

    def _sample(self):
        sample = self.simulation.sample()
        if sample is None:
            self.readings.setText(f"SIMULATED · no valid sample ({self.simulation.status})")
            return
        profile = PROFILES[sample.sensor]
        if sample.sensor == "webcam":
            self.readings.setText(
                f"SIMULATED · no camera feed · frame marker {sample.values['frame_placeholder']:.0f}"
            )
        else:
            values = [f"{name} {sample.values[name]:.3f} {unit}" for name, unit in profile.channels]
            self.readings.setText("SIMULATED · " + "  |  ".join(values))
        self.chart.samples.append(sample)
        self.chart.update()
        if self._recording:
            self.recording.append(sample)
            self.record_count.setText(f"{len(self.recording)} recorded samples")
            self.export_button.setEnabled(True)
            if len(self.recording) == RECORDING_LIMIT:
                self._toggle_record()
                self.status.setText("Recording limit reached. Export the captured samples as CSV.")

    def _export(self):
        if not self.recording:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export SIMULATED sensor data", "simulated-sensors.csv", "CSV (*.csv)"
        )
        if not path:
            return
        file = QSaveFile(path)
        data = csv_recording(self.recording).encode("utf-8")
        if not file.open(QIODevice.OpenModeFlag.WriteOnly):
            self.status.setText("CSV export failed. Choose a writable location.")
            return
        if file.write(data) != len(data):
            file.cancelWriting()
            self.status.setText("CSV export failed. Check available disk space.")
        elif file.commit():
            self.status.setText("Exported CSV. Every row is labeled SIMULATED.")
        else:
            self.status.setText("CSV export failed. Choose a writable location.")
