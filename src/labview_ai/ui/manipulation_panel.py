"""Interactive controls for the offline native manipulation worker."""

from collections import deque
from dataclasses import astuple, replace
from math import cos, sin
from pathlib import Path

from PySide6.QtCore import QIODevice, QPointF, QRectF, QSaveFile, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.manipulation import (
    MAX_FRAME,
    MAX_JSON,
    MAX_OBJECTS,
    ManipulationError,
    Object,
    Scenario,
    config_fields,
    decode,
    demo,
    frame,
    from_json,
    to_json,
)
from labview_ai.robot.navigation import DT
from labview_ai.ui.cpp_navigation_process import LocalJsonProcess

GEOMETRY = (
    ("lift_min", "Lower lift limit (m)", 0, 0.5),
    ("lift_max", "Upper lift limit (m)", 0.04, 1.2),
    ("initial_lift", "Initial lift position (m)", 0, 1.2),
    ("speed", "Maximum lift speed (m/s)", 0.03, 1),
    ("acceleration", "Lift acceleration (m/s²)", 0.05, 4),
    ("open_min", "Minimum jaw opening (m)", 0.005, 0.4),
    ("open_max", "Maximum jaw opening (m)", 0.025, 0.7),
    ("jaw_speed", "Jaw opening rate (m/s)", 0.04, 0.8),
    ("mount_x", "Tool body X, right (m)", -1, 1),
    ("mount_y", "Tool body Y, forward (m)", -1, 1),
    ("mount_z", "Tool mounting Z (m)", 0.04, 1),
    ("approach_deg", "Tool approach yaw (°)", -180, 180),
    ("lateral", "Lateral tolerance (m)", 0.005, 0.2),
    ("approach", "Approach tolerance (m)", 0.01, 0.35),
    ("vertical", "Vertical tolerance (m)", 0.002, 0.05),
    ("carry_clearance", "Minimum carry clearance (m)", 0.02, 0.4),
    ("max_mass", "Virtual payload limit (kg)", 0.01, 3),
)
SHAPES = ("Sphere", "Box")


class ManipulationProcess(LocalJsonProcess):
    environment_key = "LABVIEW_AI_CPP_MANIPULATION"
    executable = "robot_cpp_manipulation"
    display_name = "C++ manipulation"
    max_frame = MAX_FRAME
    encode = staticmethod(frame)
    decode = staticmethod(decode)


def _label(text=""):
    widget = QLabel(text)
    widget.setWordWrap(True)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


def _button(layout, text, callback):
    widget = QPushButton(text)
    widget.clicked.connect(callback)
    layout.addWidget(widget)
    return widget


def _real(low, high):
    spin = QDoubleSpinBox()
    spin.setDecimals(4)
    spin.setRange(low, high)
    spin.setSingleStep(0.01)
    return spin


class ManipulationView(QWidget):
    """Side elevation in the robot frame. Depth is shown on the lift axis."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 190)
        self.setAccessibleName("Simulated robot lift, jaw opening and object height")
        self.scene = demo()
        self.snapshot = None
        self.selected = 0

    def paintEvent(self, _event):  # noqa: N802
        paint = QPainter(self)
        paint.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint.fillRect(self.rect(), QColor("#142233"))
        paint.setPen(QColor("#c1d6e9"))
        paint.drawText(14, 22, "SIMULATED · Lift elevation")
        s = self.snapshot
        if s is None:
            paint.drawText(
                self.rect(), Qt.AlignmentFlag.AlignCenter, "Initialize the virtual manipulator"
            )
            return
        scene = self.scene
        floor = self.height() - 31
        scale = min(
            (self.width() - 35) / 2.35, (floor - 25) / (scene.lift_max + scene.mount_z + 0.18)
        )
        anchor = self.width() * 0.33

        def point(y, z):
            return QPointF(anchor + y * scale, floor - z * scale)

        paint.setPen(QPen(QColor("#687a8f"), 1.3))
        paint.drawLine(QPointF(12, floor), QPointF(self.width() - 12, floor))
        paint.drawText(14, self.height() - 10, "Floor · +Y forward →")
        paint.fillRect(QRectF(point(-0.28, 0.10), point(0.26, 0.01)), QColor("#42617c"))
        paint.setPen(QPen(QColor("#91abc6"), 2))
        for offset in (-0.19, 0.16):
            paint.drawEllipse(point(offset, 0.055), 0.045 * scale, 0.045 * scale)
        paint.drawLine(point(0, 0.10), point(0, scene.mount_z + scene.lift_max))
        paint.setPen(QPen(QColor("#f3c989"), 1.5, Qt.PenStyle.DashLine))
        target_z = scene.mount_z + s.target
        paint.drawLine(point(0, target_z), point(scene.mount_y, target_z))
        top = scene.mount_z + s.lift
        paint.setPen(QPen(QColor("#65dfd7"), 3))
        paint.drawLine(point(0, top), point(scene.mount_y, top))
        jaw = point(scene.mount_y, top)
        paint.drawLine(jaw, jaw + QPointF(0, 12))
        pose = s.pose
        lookup = {o.id: o for o in scene.objects}
        for number, xyz in s.objects:
            obj = lookup.get(number)
            if obj is None:
                continue
            dx, dy = xyz[0] - pose.x, xyz[1] - pose.y
            ahead = -dx * sin(pose.heading) + dy * cos(pose.heading)
            mark = point(ahead, xyz[2])
            radius = obj.diameter * scale / 2
            color = (
                "#6cefad"
                if number == s.held
                else "#f2ac71"
                if number == self.selected
                else "#97abc0"
            )
            paint.setPen(QPen(QColor(color), 2))
            bounds = QRectF(mark.x() - radius, mark.y() - radius, 2 * radius, 2 * radius)
            if obj.shape == 0:
                paint.drawEllipse(bounds)
            else:
                paint.drawRect(bounds)
            paint.drawText(mark + QPointF(radius + 4, -5), f"#{number}")
        # Inset looks down on the two jaws so the lateral opening is visible.
        x, y = self.width() - 98, 54
        paint.fillRect(QRectF(x - 42, y - 20, 126, 62), QColor("#1d344b"))
        paint.setPen(QColor("#c1d6e9"))
        paint.drawText(x - 33, y - 3, "Jaw opening")
        jaw_x = 48 * s.opening / scene.open_max
        paint.setPen(QPen(QColor("#65dfd7"), 2.5))
        paint.drawLine(QPointF(x, y + 15), QPointF(x + 4, y + 28))
        paint.drawLine(QPointF(x + jaw_x, y + 15), QPointF(x + jaw_x - 4, y + 28))


class ManipulationPanel(QWidget):
    settings_key = "manipulation_simulation/v1"

    def __init__(self, settings, navigation, vision, parent=None):
        super().__init__(parent)
        self.settings, self.navigation, self.vision = settings, navigation, vision
        self.worker = self.snapshot = None
        self._active = demo()
        self._ready_to_arm = False
        self._stop_queued = False
        self._closing = False
        self.events = deque(maxlen=80)
        self.timer = QTimer(self, interval=50)
        self.timer.timeout.connect(self._tick)
        root = QVBoxLayout(self)
        title = _label("Manipulation Simulation")
        title.setObjectName("app_title")
        root.addWidget(title)
        root.addWidget(_label("SIMULATED · HYPOTHETICAL lift, gripper, travel and payload limits"))
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        self._operate()
        self._configuration()
        self._scene()
        files = QHBoxLayout()
        _button(files, "Save setup", self.save_local)
        _button(files, "Open scenario", self._open)
        _button(files, "Export scenario", self._export)
        files.addStretch()
        root.addLayout(files)
        self.message = _label("Initialize to start the local C++ worker.")
        root.addWidget(self.message)
        self.load(demo())
        if settings and settings.contains(self.settings_key):
            try:
                self.load(from_json(settings.value(self.settings_key)))
            except ManipulationError as error:
                self.message.setText(str(error))
        self._controls()

    def _operate(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        top = QHBoxLayout()
        self.init_button = _button(top, "Initialize", self.initialize)
        self.pause_button = QCheckBox("Pause virtual clock")
        self.pause_button.toggled.connect(self._controls)
        top.addWidget(self.pause_button)
        self.step_button = _button(top, "Step 50 ms", self.step)
        self.stop_button = _button(top, "Stop", self.emergency_stop)
        top.addStretch()
        layout.addLayout(top)

        actions = QGridLayout()
        self.buttons = {}
        for i, (command, label) in enumerate(
            (
                ("HOME", "Home lift"),
                ("MOVE", "Move lift"),
                ("OPEN", "Open gripper"),
                ("CLOSE", "Close gripper"),
                ("GRASP", "Attempt grasp"),
                ("CARRY", "Lift payload"),
                ("RELEASE", "Release object"),
                ("RESET", "Reset fault / stop"),
            )
        ):
            item = QPushButton(label)
            item.clicked.connect(lambda _checked=False, name=command: self.action(name))
            self.buttons[command] = item
            actions.addWidget(item, i // 4, i % 4)
        layout.addLayout(actions)
        inputs = QHBoxLayout()
        self.target = _real(-1, 2)
        self.target.setValue(0.40)
        self.target.setSuffix(" m")
        self.target.setAccessibleName("Lift target in metres")
        inputs.addWidget(_label("Lift target"))
        inputs.addWidget(self.target)
        self.object_choice = QComboBox()
        self.object_choice.setAccessibleName("Virtual object ID")
        self.object_choice.currentIndexChanged.connect(self._selection)
        inputs.addWidget(_label("Object"))
        inputs.addWidget(self.object_choice, 1)
        layout.addLayout(inputs)

        split = QHBoxLayout()
        self.view = ManipulationView()
        split.addWidget(self.view, 3)
        details = QVBoxLayout()
        self.telemetry = _label("Worker idle")
        details.addWidget(self.telemetry)
        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setAccessibleName("Simulated manipulation event history")
        self.history.setMinimumWidth(235)
        details.addWidget(self.history, 1)
        split.addLayout(details, 2)
        layout.addLayout(split, 1)
        self.tabs.addTab(page, "Operate")

    def _configuration(self):
        page = QScrollArea()
        page.setWidgetResizable(True)
        body = QWidget()
        form = QFormLayout(body)
        self.geometry = {}
        for key, caption, low, high in GEOMETRY:
            field = _real(low, high)
            form.addRow(caption, field)
            self.geometry[key] = field
        form.addRow(_label("Initialize applies the edited hypothetical geometry."))
        page.setWidget(body)
        self.tabs.addTab(page, "Geometry")

    def _scene(self):
        page = QWidget()
        root = QVBoxLayout(page)
        presets = QHBoxLayout()
        _button(presets, "Load reachable demo", lambda: self.load(demo()))
        _button(presets, "Load out-of-reach demo", lambda: self.load(demo(far=True)))
        _button(presets, "Copy virtual vision scene", self._copy_vision)
        root.addLayout(presets)
        self.source = _label("Scene objects start on the virtual floor. Initialize applies edits.")
        root.addWidget(self.source)
        self.objects = QTableWidget(0, 6)
        self.objects.setHorizontalHeaderLabels(
            ("ID", "Shape", "Diameter (m)", "Mass (kg)", "X (m)", "Y (m)")
        )
        self.objects.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.objects, 1)
        actions = QHBoxLayout()
        _button(actions, "Add object", self._add_object)
        _button(actions, "Remove selected", self._remove_object)
        actions.addStretch()
        root.addLayout(actions)
        inject = QHBoxLayout()
        self.fault_choice = QComboBox()
        self.fault_choice.addItems(
            ("Missing end stop", "Stalled lift", "Lost payload", "Failed release", "Missed grasp")
        )
        inject.addWidget(self.fault_choice, 1)
        self.inject_button = _button(inject, "Inject virtual fault", self._inject)
        root.addLayout(inject)
        self.tabs.addTab(page, "Scene and faults")
        self.scene_blockers = ()

    def _selection(self):
        if hasattr(self, "view"):
            self.view.selected = self.object_choice.currentData() or 0
            self.view.update()

    def _append(self, obj):
        row = self.objects.rowCount()
        self.objects.insertRow(row)
        for col, value in enumerate(
            (obj.id, SHAPES[obj.shape], obj.diameter, obj.mass, obj.x, obj.y)
        ):
            self.objects.setItem(row, col, QTableWidgetItem(str(value)))

    def _add_object(self):
        if self.objects.rowCount() < MAX_OBJECTS:
            existing = {self.objects.item(row, 0).text() for row in range(self.objects.rowCount())}
            identifier = next(i for i in range(1, MAX_OBJECTS + 1) if str(i) not in existing)
            self._append(Object(identifier, 0, 0.26, 0.18, 0.70, 1.23))

    def _remove_object(self):
        if self.objects.currentRow() >= 0:
            self.objects.removeRow(self.objects.currentRow())

    def load(self, scenario):
        for key, control in self.geometry.items():
            control.setValue(getattr(scenario, key))
        self.objects.setRowCount(0)
        for obj in scenario.objects:
            self._append(obj)
        self.scene_blockers = scenario.blockers
        self.source.setText(
            f"{len(scenario.objects)} initial virtual objects and {len(scenario.blockers)} scene obstructions. "
            "Initialize applies this setup."
        )

    def _copy_vision(self):
        try:
            setup = self.vision()
            if setup is None:
                raise ManipulationError("The virtual vision scene is unavailable.")
            objects = tuple(
                Object(i, 0, ball.radius * 2, 0.18, ball.x, ball.y)
                for i, ball in enumerate(setup.balls, 1)
            )
            scenario = replace(self.scenario(), objects=objects, blockers=setup.blocks)
            to_json(scenario)
            self.load(scenario)
            self.source.setText(
                "Copied virtual vision-scene ground truth with hypothetical 0.18 kg masses. "
                "Initialize applies it."
            )
        except ValueError as error:
            self.message.setText(str(error))

    def scenario(self):
        try:
            rows = (
                tuple(self.objects.item(row, col).text().strip() for col in range(6))
                for row in range(self.objects.rowCount())
            )
            objects = tuple(
                Object(int(i), SHAPES.index(shape.title()), *map(float, values))
                for i, shape, *values in rows
            )
        except (AttributeError, ValueError) as error:
            raise ManipulationError(
                "Use integer IDs, Sphere or Box, and numeric sizes and positions."
            ) from error
        return Scenario(
            **{key: control.value() for key, control in self.geometry.items()},
            objects=objects,
            blockers=self.scene_blockers,
        )

    def initialize(self):
        if self._closing:
            return
        if self.snapshot and (self.snapshot.held or self.snapshot.busy):
            self.message.setText("Finish motion and release any held object before initializing.")
            return
        try:
            scene = self.scenario()
            pose, _, blockers = self.navigation()
            fields = config_fields(scene, pose, blockers)
        except ManipulationError as error:
            self.message.setText(str(error))
            return
        self._dispose_worker()
        self._active = self.view.scene = scene
        self.snapshot = self.view.snapshot = None
        self.events.clear()
        self.history.clear()
        self.object_choice.clear()
        for obj in scene.objects:
            self.object_choice.addItem(f"#{obj.id} · {SHAPES[obj.shape]} ({obj.mass:g} kg)", obj.id)
        self._ready_to_arm = True
        self._stop_queued = False
        self.worker = ManipulationProcess(self)
        self.worker.updated.connect(self._update)
        self.worker.failed.connect(self._failed)
        self.message.setText("Starting the local C++ manipulation worker…")
        self.worker.start(fields)
        if self.worker.ready or self.worker.pending:
            self.timer.start()
        self._controls()

    def _dispose_worker(self):
        if self.worker is not None:
            self.worker.dispose()
            self.worker = None

    def _update(self, snap):
        previous = self.snapshot
        self.snapshot = self.view.snapshot = snap
        self.view.update()
        if self._ready_to_arm:
            self._ready_to_arm = False
            self.worker.send("INIT", (snap.tick * DT,))
        elif self._stop_queued:
            self._stop_queued = False
            self.worker.send("STOP")
        if (
            previous is None
            or (snap.state, snap.reason) != (previous.state, previous.reason)
            or (not snap.accepted and snap.rejection)
        ):
            self.events.append(
                f"{snap.tick * DT:6.2f} s  {snap.state}  {snap.rejection or snap.reason}"
            )
            self.history.setPlainText("\n".join(self.events))
            self.history.verticalScrollBar().setValue(self.history.verticalScrollBar().maximum())
        self.telemetry.setText(
            f"{snap.state}  ·  t={snap.tick * DT:.2f} s\n"
            f"Lift {snap.lift:.3f} m  →  {snap.target:.3f} m  |  {snap.velocity:+.3f} m/s\n"
            f"Travel {self._active.lift_min:.3f}–{self._active.lift_max:.3f} m\n"
            f"Jaws {snap.opening:.3f} m  →  {snap.jaw_target:.3f} m\n"
            f"End stops  lower {'ON' if snap.lower else 'OFF'}  ·  upper {'ON' if snap.upper else 'OFF'}\n"
            f"Payload {'#' + str(snap.held) + ' attached' if snap.held else 'free'}"
            f"  ·  Chassis {'stationary' if snap.stationary else 'moving'}"
        )
        self.message.setText(snap.rejection or snap.reason)
        self._controls()

    def _failed(self, reason):
        self.timer.stop()
        self.snapshot = self.view.snapshot = None
        self.view.update()
        self.telemetry.setText("SIMULATED · worker unavailable")
        self.message.setText(reason)
        self._controls()

    def _controls(self):
        pending = self.worker is not None and self.worker.pending
        self.init_button.setEnabled(
            not pending and not (self.snapshot and (self.snapshot.held or self.snapshot.busy))
        )
        self.step_button.setEnabled(self.snapshot is not None and not pending)
        self.stop_button.setEnabled(self.snapshot is not None)
        active = self.snapshot is not None and not pending
        self.inject_button.setEnabled(active)
        for name, button in self.buttons.items():
            enabled = False
            if active:
                s = self.snapshot
                if name == "RESET":
                    enabled = s.state in ("FAULT", "STOPPED")
                elif not s.busy and s.stationary and s.state not in ("IDLE", "FAULT", "STOPPED"):
                    enabled = {
                        "GRASP": not s.held and self.object_choice.count() > 0,
                        "CARRY": bool(s.held),
                        "RELEASE": bool(s.held),
                        "HOME": not s.held,
                        "OPEN": not s.held,
                        "CLOSE": not s.held,
                    }.get(name, True)
            button.setEnabled(enabled)

    def action(self, name):
        s = self.snapshot
        if not s or not self.worker or self.worker.pending:
            return
        pose, still, _ = self.navigation()
        if name != "RESET" and (s.pose != pose or not still or not s.stationary):
            self.message.setText(
                "Stop the virtual chassis and step to refresh its pose before manipulation."
            )
            return
        values = {
            "MOVE": (self.target.value(),),
            "CARRY": (self.target.value(),),
            "GRASP": (self.object_choice.currentData() or 0,),
        }.get(name, ())
        self.worker.send(name, (s.tick * DT, *values))
        self._controls()

    def _inject(self):
        if self.snapshot and self.worker and not self.worker.pending:
            self.worker.send(
                "INJECT", (self.snapshot.tick * DT, self.fault_choice.currentIndex() + 1)
            )
            self._controls()

    def step(self):
        if self.snapshot and self.worker and not self.worker.pending:
            pose, still, _ = self.navigation()
            self.worker.send("STEP", (*astuple(pose), int(still)))
            self._controls()

    def _tick(self):
        if self.pause_button.isChecked() or not self.snapshot or self.worker.pending:
            return
        pose, still, _ = self.navigation()
        if self.snapshot.busy or (self.snapshot.pose, self.snapshot.stationary) != (pose, still):
            self.step()

    def emergency_stop(self):
        if self.snapshot and self.worker:
            self.pause_button.setChecked(True)
            if self.worker.pending:
                self._stop_queued = True
            else:
                self.worker.send("STOP")
            self._controls()

    def save_local(self):
        try:
            raw = to_json(self.scenario())
            if self.settings is None:
                raise ManipulationError("Local settings are unavailable.")
            self.settings.setValue(self.settings_key, raw)
            self.settings.sync()
            if self.settings.status() != self.settings.Status.NoError:
                raise ManipulationError("Could not save manipulation settings.")
            self.message.setText("Initial hypothetical setup saved locally.")
        except ManipulationError as error:
            self.message.setText(str(error))

    def _open(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open manipulation scenario", "", "JSON (*.json)"
        )
        if path:
            try:
                with Path(path).open("rb") as stream:
                    self.load(from_json(stream.read(MAX_JSON + 1)))
            except (OSError, ManipulationError) as error:
                self.message.setText(str(error))

    def _export(self):
        try:
            content = to_json(self.scenario()).encode("utf-8")
        except ManipulationError as error:
            self.message.setText(str(error))
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export simulated manipulation scene",
            "manipulation-scenario.json",
            "JSON (*.json)",
        )
        if not path:
            return
        file = QSaveFile(path)
        if not file.open(QIODevice.OpenModeFlag.WriteOnly):
            self.message.setText("Could not open the export file.")
        elif file.write(content) != len(content):
            file.cancelWriting()
            self.message.setText("Could not write the export file.")
        else:
            self.message.setText(
                "Exported simulated scene." if file.commit() else "Scene export failed."
            )

    def stop(self):
        self._closing = True
        self.timer.stop()
        self._dispose_worker()
