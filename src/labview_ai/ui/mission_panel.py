"""Supervise one native pick-and-carry simulation from the desktop."""

import json
from collections import deque
from dataclasses import asdict, astuple
from math import cos, degrees, radians, sin
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.mission import (
    COLORS,
    MAX_FILE,
    MAX_FRAME,
    Ball,
    MissionError,
    Scenario,
    decode,
    demo,
    fields,
    frame,
    from_json,
    to_json,
)
from labview_ai.robot.navigation import DT, Pose, Rectangle
from labview_ai.ui.cpp_navigation_process import LocalJsonProcess
from labview_ai.ui.vision_panel import VisionImage, button, label, save

FAULTS = (
    "Temporary camera occlusion",
    "Stale camera observation",
    "Navigation stall",
    "Pickup alignment fault",
    "Missed grasp",
    "Lost payload",
    "Failed release",
    "Missing lift end stop",
)
METRIC = (
    ("width", "Arena width (m)", 1, 12),
    ("height", "Arena height (m)", 1, 12),
    ("sx", "Start X (m)", 0, 12),
    ("sy", "Start Y (m)", 0, 12),
    ("yaw", "Start yaw (°)", -360, 360),
    ("dest_x", "Delivery X (m)", 0, 12),
    ("dest_y", "Delivery Y (m)", 0, 12),
    ("tolerance", "Delivery center tolerance (m)", 0.035, 0.35),
    ("center_height", "Ball center-height assumption (m)", 0, 1),
)


class MissionProcess(LocalJsonProcess):
    environment_key = "LABVIEW_AI_CPP_MISSION"
    executable = "robot_cpp_mission"
    display_name = "C++ mission"
    max_frame = MAX_FRAME
    encode = staticmethod(frame)
    decode = staticmethod(decode)


class MissionMap(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(310, 220)
        self.setAccessibleName(
            "Simulated mission map with planned route, chassis, balls and delivery zone"
        )
        self.scene = demo()
        self.status = None
        self.trace = deque(maxlen=800)
        self.odometry = deque(maxlen=800)

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#132235"))
        p.setPen(QColor("#b7c9dd"))
        p.drawText(12, 19, "SIMULATED · Mission map")
        scene = self.scene
        scale = min((self.width() - 36) / scene.width, (self.height() - 45) / scene.height)
        left = (self.width() - scene.width * scale) / 2
        bottom = (self.height() + scene.height * scale) / 2 + 6

        def point(x, y):
            return QPointF(left + x * scale, bottom - y * scale)

        map_rect = QRectF(point(0, scene.height), point(scene.width, 0))
        p.fillRect(map_rect, QColor("#1c3145"))
        p.setPen(QPen(QColor("#31495c"), 1))
        for x in range(1, int(scene.width) + 1):
            p.drawLine(point(x, 0), point(x, scene.height))
        for y in range(1, int(scene.height) + 1):
            p.drawLine(point(0, y), point(scene.width, y))
        for box in scene.obstacles:
            rect = QRectF(point(box.x, box.y + box.height), point(box.x + box.width, box.y))
            p.fillRect(rect, QColor("#764d4d"))
            p.setPen(QPen(QColor("#d89b88"), 1.1))
            p.drawRect(rect)
        drop = point(*scene.destination)
        r = max(4, scene.tolerance * scale)
        p.setPen(QPen(QColor("#80f9b8"), 1.8))
        p.drawEllipse(drop, r, r)
        p.drawText(drop + QPointF(11, -5), "Delivery")
        status = self.status or {}
        route = status.get("route", [])
        if route:
            p.setPen(QPen(QColor("#ceb7ff"), 1.6, Qt.PenStyle.DashLine))
            p.drawPolyline(
                QPolygonF([point(*status["route_origin"]), *(point(*xy) for xy in route)])
            )
        for points, color, style in (
            (self.trace, "#59d4e1", Qt.PenStyle.SolidLine),
            (self.odometry, "#ffc97a", Qt.PenStyle.DotLine),
        ):
            if points:
                p.setPen(QPen(QColor(color), 1.6, style))
                p.drawPolyline(QPolygonF([point(*xy) for xy in points]))
        target = status.get("target")
        if target:
            location = point(*target["map"])
            p.setPen(QPen(QColor("#f7d28b"), 1.2))
            p.drawEllipse(location, 7, 7)
        pose = status.get("truth", astuple(scene.start))
        center = point(*pose[:2])
        p.setPen(QPen(QColor("#65e5e2"), 2))
        p.drawEllipse(center, 0.30 * scale, 0.30 * scale)
        p.drawLine(
            center, center + QPointF(-sin(pose[2]) * 0.30 * scale, -cos(pose[2]) * 0.30 * scale)
        )
        colors = ("#f37375", "#77e59c", "#89a8ff")
        objects = status.get(
            "objects", [(i, b.x, b.y, b.radius) for i, b in enumerate(scene.balls, 1)]
        )
        for identifier, x, y, _ in objects:
            if not 1 <= identifier <= len(scene.balls):
                continue
            ball = scene.balls[identifier - 1]
            mark = point(x, y)
            p.setPen(QPen(QColor("#eef6ff"), 2 if identifier == status.get("held") else 1))
            p.setBrush(QColor(colors[ball.color]))
            p.drawEllipse(mark, ball.radius * scale, ball.radius * scale)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawText(mark + QPointF(8, -7), str(identifier))


class MissionPanel(QWidget):
    settings_key = "autonomous_mission/v1"

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.worker = self.status = self.report = None
        self.scene = demo()
        self._camera_id = 0
        self._start_queued = self._stop_queued = self._closing = False
        self._reset_pending = False
        self._staged_fault = 0
        self._export_path = ""
        self.timer = QTimer(self, interval=48)
        self.timer.timeout.connect(self._tick)
        root = QVBoxLayout(self)
        title = label("Autonomous Mission Simulation")
        title.setObjectName("app_title")
        root.addWidget(title)
        root.addWidget(label("SIMULATED · C++ vision, navigation and manipulation"))
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        self._run_page()
        self._setup_page()
        self.events = QPlainTextEdit()
        self.events.setReadOnly(True)
        self.events.setAccessibleName("Mission transition log")
        self.tabs.addTab(self.events, "Events")
        self.message = label("Load the demo and start the local mission worker.")
        root.addWidget(self.message)
        self.load(demo())
        if settings and settings.contains(self.settings_key):
            try:
                self.load(from_json(settings.value(self.settings_key)))
            except MissionError as error:
                self.message.setText(str(error))
        self._controls()

    def _run_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        actions = QHBoxLayout()
        self.start_button = button(actions, "Start Autonomous Mission", self.start)
        self.start_button.setObjectName("primary")
        self.pause = QCheckBox("Pause")
        self.pause.toggled.connect(self._controls)
        actions.addWidget(self.pause)
        self.step_button = button(actions, "Step 50 ms", self.step)
        self.stop_button = button(actions, "Stop", self.stop)
        self.reset_button = button(actions, "Reset", self.reset)
        actions.addStretch()
        layout.addLayout(actions)
        display = QHBoxLayout()
        self.map = MissionMap()
        self.image = VisionImage()
        display.addWidget(self.map, 3)
        display.addWidget(self.image, 2)
        layout.addLayout(display, 1)
        self.telemetry = label("Awaiting initialization")
        layout.addWidget(self.telemetry)
        self.progress = QProgressBar()
        self.progress.setRange(0, 5)
        self.progress.setFormat("%v/5 verified milestones")
        layout.addWidget(self.progress)
        failures = QHBoxLayout()
        self.fault = QComboBox()
        self.fault.addItems(FAULTS)
        failures.addWidget(self.fault, 1)
        self.inject_button = button(failures, "Inject virtual fault", self.inject)
        self.export_button = button(failures, "Export mission evidence", self.export)
        layout.addLayout(failures)
        self.tabs.addTab(page, "Mission")

    def _setup_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        banner = QHBoxLayout()
        button(banner, "Load demo mission", lambda: self.load(demo()))
        button(banner, "Save setup", self.save_local)
        button(banner, "Open scenario", self.open_scenario)
        button(banner, "Export scenario", self.export_scenario)
        banner.addStretch()
        layout.addLayout(banner)
        split = QHBoxLayout()
        form = QFormLayout()
        self.color = QComboBox()
        self.color.addItems(COLORS)
        form.addRow("Target ball color", self.color)
        self.values = {}
        for key, caption, lo, hi in METRIC:
            spin = QDoubleSpinBox()
            spin.setDecimals(3)
            spin.setRange(lo, hi)
            spin.setSingleStep(0.05)
            form.addRow(caption, spin)
            self.values[key] = spin
        self.use_height = QCheckBox("Use known simulated ball center height")
        self.use_height.toggled.connect(self.values["center_height"].setEnabled)
        form.addRow(self.use_height)
        split.addLayout(form)
        tables = QVBoxLayout()
        self.balls = self._table(
            tables,
            "Virtual balls",
            ("X (m)", "Y (m)", "Radius (m)", "Mass (kg)", "Color"),
            (1.08, 2.03, 0.13, 0.18, "Red"),
            8,
        )
        self.obstacles = self._table(
            tables,
            "Obstructions",
            ("X (m)", "Y (m)", "Width (m)", "Depth (m)"),
            (2.65, 0, 0.80, 2.45),
            20,
        )
        split.addLayout(tables, 1)
        layout.addLayout(split, 1)
        self.tabs.addTab(page, "Scene and delivery")

    def _table(self, layout, title, headers, example, maximum):
        layout.addWidget(label(title))
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(table, 1)
        row = QHBoxLayout()
        button(
            row,
            "Add row",
            lambda: self._add(table, example) if table.rowCount() < maximum else None,
        )
        button(
            row,
            "Remove selected",
            lambda: table.removeRow(table.currentRow()) if table.currentRow() >= 0 else None,
        )
        row.addStretch()
        layout.addLayout(row)
        return table

    @staticmethod
    def _add(table, values):
        row = table.rowCount()
        table.insertRow(row)
        for i, value in enumerate(values):
            table.setItem(row, i, QTableWidgetItem(str(value)))

    @staticmethod
    def _read_rows(table):
        for row in range(table.rowCount()):
            yield tuple(table.item(row, col).text() for col in range(table.columnCount()))

    def scenario(self):
        value = {key: field.value() for key, field in self.values.items()}
        try:
            balls = tuple(
                Ball(*map(float, xy), COLORS.index(color.strip().title()))
                for *xy, color in self._read_rows(self.balls)
            )
            obstacles = tuple(
                Rectangle(*map(float, row)) for row in self._read_rows(self.obstacles)
            )
        except (AttributeError, ValueError) as error:
            raise MissionError(
                "Use numeric coordinates, sizes and mass, and Red, Green or Blue."
            ) from error
        return Scenario(
            self.color.currentIndex(),
            value["width"],
            value["height"],
            Pose(value["sx"], value["sy"], radians(value["yaw"])),
            (value["dest_x"], value["dest_y"]),
            value["tolerance"],
            value["center_height"] if self.use_height.isChecked() else None,
            balls,
            obstacles,
        )

    def load(self, scene):
        self.color.setCurrentIndex(scene.color)
        values = (
            scene.width,
            scene.height,
            scene.start.x,
            scene.start.y,
            degrees(scene.start.heading),
            *scene.destination,
            scene.tolerance,
            scene.center_height or 0,
        )
        for field, value in zip(self.values.values(), values, strict=True):
            field.setValue(value)
        self.use_height.setChecked(scene.center_height is not None)
        self.values["center_height"].setEnabled(self.use_height.isChecked())
        self.balls.setRowCount(0)
        for ball in scene.balls:
            self._add(self.balls, (*astuple(ball)[:4], COLORS[ball.color]))
        self.obstacles.setRowCount(0)
        for obstacle in scene.obstacles:
            self._add(self.obstacles, astuple(obstacle))
        if self.status is None:
            self.map.scene = scene
            self.map.update()
        self.message.setText("Scenario staged. Start applies it to a new simulation.")

    def start(self):
        if (
            self._closing
            or (self.worker and self.worker.pending)
            or (self.status and self.status["phase"] != "IDLE")
        ):
            return
        try:
            scene = self.scenario()
            config = fields(scene)
        except MissionError as error:
            self.message.setText(str(error))
            return
        self._dispose()
        self.scene = self.map.scene = scene
        self.status = self.report = None
        self._clear_views()
        self._start_queued = True
        self._stop_queued = False
        self._reset_pending = False
        self.pause.setChecked(False)
        self.worker = MissionProcess(self)
        self.worker.updated.connect(self._update)
        self.worker.failed.connect(self._failed)
        self.message.setText("Starting the native C++ mission worker…")
        self.worker.start(config)
        if self.worker.ready or self.worker.pending:
            self.timer.start()
        self._controls()

    def _clear_views(self):
        self._camera_id = 0
        self.map.status = None
        self.map.trace.clear()
        self.map.odometry.clear()
        self.map.update()
        self.image.show_result(None)
        self.events.clear()
        self.progress.setValue(0)

    def _dispose(self):
        if self.worker is not None:
            self.worker.dispose()
            self.worker = None

    def _failed(self, reason):
        self.status = None
        self._start_queued = self._stop_queued = self._reset_pending = False
        self._export_path = ""
        self.timer.stop()
        self.telemetry.setText("Worker unavailable · last display is historical")
        self.message.setText(reason)
        self._controls()

    def _update(self, reply):
        if self._closing:
            return
        status = reply.status
        previous = self.status
        if previous and status["tick"] < previous["tick"] and not self._reset_pending:
            self.worker.close()
            self._failed("Mission worker returned a stale simulation snapshot.")
            return
        self._reset_pending = False
        self.status = self.map.status = status
        if previous is None or status["tick"] != previous["tick"]:
            self.map.trace.append(tuple(status["truth"][:2]))
            self.map.odometry.append(tuple(status["odometry"][:2]))
        if reply.rgb is not None:
            image = status["image"]
            boxes = [{"box": box[:4], "pixel": box[4:6]} for box in image["boxes"]]
            self.image.show_rgb(image["width"], image["height"], reply.rgb, boxes)
            self._camera_id = status["frame_id"]
        self.map.update()
        if not previous or status["events"] != previous["events"]:
            self.events.setPlainText(
                "\n".join(
                    f"{tick * DT:6.2f} s  {phase}  {reason}"
                    for tick, phase, reason in status["events"]
                )
            )
        evidence = {row[1] for row in status["events"]}
        self.progress.setValue(
            sum(
                phase in evidence
                for phase in (
                    "TARGET_DETECTED",
                    "GRASPING",
                    "LIFTING",
                    "LOWERING",
                    "COMPLETED",
                )
            )
        )
        x, y, _ = status["truth"]
        ox, oy, _ = status["odometry"]
        target = status["target"]
        ball = (
            f"{COLORS[self.scene.color]} estimate ({target['map'][0]:.2f}, {target['map'][1]:.2f}) m"
            f" · age {(status['tick'] - target['tick']) * DT:.2f} s"
            if target
            else "No metric target selected"
        )
        placement = status["placement_error"]
        self.telemetry.setText(
            f"{status['phase']}  ·  t={status['tick'] * DT:.2f} s  ·  {ball}\n"
            f"Truth ({x:.2f}, {y:.2f}) m  ·  Odometry ({ox:.2f}, {oy:.2f}) m\n"
            f"Lift {status['lift']:.3f} m  ·  Jaws {status['jaw']:.3f} m  ·  "
            f"{'Holding #' + str(status['held']) if status['held'] else 'Payload free'}"
            + (f"  ·  Placement error {placement * 1000:.1f} mm" if placement is not None else "")
        )
        self.message.setText(
            status["reason"] if status["accepted"] else "Command refused. Review current state."
        )
        if "trajectory" in status:
            self.report = status
            if self._export_path:
                path, self._export_path = self._export_path, ""
                raw = json.dumps(
                    {
                        "schema": "robot-mission-evidence/v1",
                        "mode": "SIMULATED",
                        "scenario": asdict(self.scene),
                        "result": status,
                    },
                    indent=2,
                ).encode("utf-8")
                self.message.setText(
                    "Saved simulated mission evidence."
                    if save(path, raw)
                    else "Evidence export failed."
                )
        if self._stop_queued:
            self._start_queued = self._stop_queued = False
            self.worker.send("STOP")
        elif self._start_queued:
            if self._staged_fault:
                fault, self._staged_fault = self._staged_fault, 0
                self.worker.send("INJECT", (status["tick"], fault))
            else:
                self._start_queued = False
                self.worker.send("START", (status["tick"],))
        self._controls()

    def _controls(self):
        pending = bool(self.worker and self.worker.pending)
        active = bool(self.status and self.status["active"])
        idle = self.status is None or self.status["phase"] == "IDLE"
        self.start_button.setEnabled(not pending and idle)
        self.pause.setEnabled(active)
        self.step_button.setEnabled(active and not pending and self.pause.isChecked())
        self.stop_button.setEnabled(active or self._start_queued)
        self.reset_button.setEnabled(self.status is not None and not active and not pending)
        self.inject_button.setEnabled((idle or active) and not pending)
        self.export_button.setEnabled(self.status is not None and not pending)

    def _tick(self):
        if self.worker is None or not self.status or self.worker.pending:
            return
        if self.status["frame_id"] != self._camera_id:
            self.worker.send("FRAME")
        elif self.status["active"] and not self.pause.isChecked():
            self.worker.send("STEP", (self.status["tick"], 8))
        elif not self.status["active"]:
            self.timer.stop()
        self._controls()

    def step(self):
        if self.status and self.status["active"] and self.pause.isChecked():
            self.worker.send("STEP", (self.status["tick"], 1))
            self._controls()

    def stop(self):
        if self.worker:
            self.pause.setChecked(True)
            if self.worker.pending:
                self._stop_queued = True
            else:
                self.worker.send("STOP")
            self._controls()

    def reset(self):
        if not self.status or self.status["active"] or self.worker.pending:
            return
        discard = bool(self.status["held"])
        if (
            discard
            and QMessageBox.question(
                self,
                "Reset simulated world",
                "Discard this virtual run and its held payload state?",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self._reset_pending = self.worker.send("RESET", (int(discard),))
        if self._reset_pending:
            self.report = None
            self._clear_views()
            self._controls()

    def inject(self):
        chosen = self.fault.currentIndex() + 1
        if self.status and self.status["active"]:
            self.worker.send("INJECT", (self.status["tick"], chosen))
            self._controls()
        elif not self.status or self.status["phase"] == "IDLE":
            self._staged_fault = 0 if self._staged_fault == chosen else chosen
            self.message.setText(
                f"Fault staged for next run · {self.fault.currentText()}"
                if self._staged_fault
                else "Staged fault cleared."
            )

    def save_local(self):
        try:
            raw = to_json(self.scenario())
            if self.settings is None:
                raise MissionError("Local settings are unavailable.")
            self.settings.setValue(self.settings_key, raw)
            self.settings.sync()
            if self.settings.status() != self.settings.Status.NoError:
                raise MissionError("Could not save local mission settings.")
            self.message.setText("Saved virtual scenario locally.")
        except MissionError as error:
            self.message.setText(str(error))

    def open_scenario(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open simulated mission", "", "JSON (*.json)")
        if path:
            try:
                with Path(path).open("rb") as stream:
                    self.load(from_json(stream.read(MAX_FILE + 1)))
            except (OSError, MissionError) as error:
                self.message.setText(str(error))

    def export_scenario(self):
        try:
            content = to_json(self.scenario()).encode("utf-8")
        except MissionError as error:
            self.message.setText(str(error))
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export virtual scenario", "autonomous-mission.json", "JSON (*.json)"
        )
        if path:
            self.message.setText(
                "Saved virtual scenario." if save(path, content) else "Scenario export failed."
            )

    def export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export simulated evidence", "simulated-mission-evidence.json", "JSON (*.json)"
        )
        if path and self.worker.send("REPORT"):
            self._export_path = path
            self._controls()

    def shutdown(self):
        self._closing = True
        self.timer.stop()
        self._dispose()
