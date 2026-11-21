"""Desktop workspace for purely simulated C++ camera observations."""

import hashlib
import json
from dataclasses import asdict, astuple
from math import degrees
from pathlib import Path

from PySide6.QtCore import QIODevice, QRectF, QSaveFile, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.navigation import DT
from labview_ai.robot.vision import (
    COLORS,
    DEMO_OCCLUDER,
    MAX_JSON,
    MAX_OBJECTS,
    Ball,
    Block,
    Camera,
    Capture,
    Detector,
    VisionError,
    VisionScenario,
    demo_vision,
    scenario_from_json,
    scenario_to_json,
)
from labview_ai.ui.vision_process import VisionProcess


def label(text=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    return widget


def button(layout, text, action):
    widget = QPushButton(text)
    widget.clicked.connect(action)
    layout.addWidget(widget)
    return widget


def save(path, content):
    target = QSaveFile(path)
    if not target.open(QIODevice.OpenModeFlag.WriteOnly):
        return False
    if target.write(content) != len(content):
        target.cancelWriting()
        return False
    return target.commit()


class VisionImage(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(315, 200)
        self.setAccessibleName("SIMULATED camera frame with colored-ball detections")
        self.image = QImage()
        self.rows = []
        self.selected = -1

    @property
    def has_image(self):
        return not self.image.isNull()

    def show_result(self, result):
        if result is None:
            self.image = QImage()
            self.rows = []
        else:
            data = result.metadata
            self.show_rgb(data["width"], data["height"], result.rgb, data["detections"])
            return
        self.update()

    def show_rgb(self, width, height, rgb, boxes):
        self.image = QImage(rgb, width, height, 3 * width, QImage.Format.Format_RGB888).copy()
        self.rows = boxes
        self.update()

    def paintEvent(self, _event):  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#101b2a"))
        if not self.has_image:
            painter.setPen(QColor("#aabbd0"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Capture a simulated frame")
            return
        scale = min(self.width() / self.image.width(), self.height() / self.image.height())
        w, h = self.image.width() * scale, self.image.height() * scale
        painter.translate((self.width() - w) / 2, (self.height() - h) / 2)
        painter.scale(scale, scale)
        painter.drawImage(0, 0, self.image)
        for i, blob in enumerate(self.rows):
            x0, y0, x1, y1 = blob["box"]
            u, v = blob["pixel"]
            painter.setPen(QPen(QColor("#66f5db" if i == self.selected else "#f9e4a9"), 1.7))
            painter.drawRect(QRectF(x0, y0, x1 + 1 - x0, y1 + 1 - y0))
            painter.drawEllipse(QRectF(u - 2, v - 2, 4, 4))
            painter.drawText(x0, max(y0 - 4, 14), str(i + 1))
        painter.fillRect(QRectF(4, h / scale - 20, 82, 16), QColor("#102337"))
        painter.setPen(QColor("#ecf6ff"))
        painter.drawText(8, self.image.height() - 8, "SIMULATED")


class VisionPanel(QWidget):
    preview_requested = Signal(object)
    settings_key = "vision_simulation/v1"

    def __init__(self, settings, navigation, parent=None):
        super().__init__(parent)
        self.settings, self.navigation = settings, navigation
        self.worker = VisionProcess(self)
        self.worker.completed.connect(self._display)
        self.worker.failed.connect(self._failure)
        self.result = None
        self.sequence = 0
        self._loading = True
        self._activated = False
        self._dirty = False
        self._closing = False
        self.pose_timer = QTimer(self, interval=350)
        self.pose_timer.timeout.connect(self.refresh_pose)
        layout = QVBoxLayout(self)
        heading = label("Vision Simulation")
        heading.setObjectName("app_title")
        layout.addWidget(heading)
        layout.addWidget(label("SIMULATED · Virtual camera and C++ color-blob detection"))
        bar = QHBoxLayout()
        self.capture_button = button(bar, "Capture frame", self.capture)
        self.follow = QCheckBox("Refresh when virtual pose changes")
        self.follow.setChecked(True)
        bar.addWidget(self.follow)
        bar.addStretch()
        layout.addLayout(bar)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self._frame_page()
        self._camera_page()
        self._scene_page()
        files = QHBoxLayout()
        button(files, "Save setup", self.save_local)
        button(files, "Open scenario", self.open_scenario)
        button(files, "Export scenario", self.export_scenario)
        self.export_button = button(files, "Export observation JSON", self.export_result)
        layout.addLayout(files)
        self.status = label()
        layout.addWidget(self.status)
        self.load(demo_vision())
        if settings and settings.contains(self.settings_key):
            try:
                self.load(scenario_from_json(settings.value(self.settings_key)))
            except VisionError as error:
                self.status.setText(str(error))

    def _frame_page(self):
        page = QWidget()
        split = QHBoxLayout(page)
        self.image = VisionImage()
        split.addWidget(self.image, 3)
        side = QVBoxLayout()
        self.detections = QComboBox()
        self.detections.setAccessibleName("Selected ball detection")
        self.detections.currentIndexChanged.connect(self._selection)
        side.addWidget(self.detections)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setMinimumWidth(220)
        side.addWidget(self.report, 1)
        self.preview_button = button(side, "Preview on navigation map", self._preview)
        split.addLayout(side, 2)
        self.tabs.addTab(page, "Camera view")

    def _controls(self, form, fields):
        controls = {}
        for key, caption, low, high in fields:
            widget = (
                QSpinBox() if isinstance(low, int) and isinstance(high, int) else QDoubleSpinBox()
            )
            if isinstance(widget, QDoubleSpinBox):
                widget.setDecimals(3)
            widget.setRange(low, high)
            widget.valueChanged.connect(self._edited)
            form.addRow(caption, widget)
            controls[key] = widget
        return controls

    def _camera_page(self):
        page = QScrollArea()
        page.setWidgetResizable(True)
        body = QWidget()
        form = QFormLayout(body)
        self.camera_controls = self._controls(
            form,
            (
                ("width", "Image width (px)", 80, 480),
                ("height", "Image height (px)", 60, 360),
                ("horizontal_fov_deg", "Horizontal field of view (°)", 35.0, 110.0),
                ("right_m", "Mount X right (m)", -1.0, 1.0),
                ("forward_m", "Mount Y forward (m)", -1.0, 1.0),
                ("height_m", "Mount height (m)", 0.08, 3.0),
                ("yaw_deg", "Mount yaw, positive left (°)", -180.0, 180.0),
                ("pitch_down_deg", "Mount pitch, positive down (°)", -35.0, 70.0),
            ),
        )
        self.color = QComboBox()
        self.color.addItems(COLORS)
        self.color.currentIndexChanged.connect(self._edited)
        form.addRow("Detect ball color", self.color)
        self.detector_controls = self._controls(
            form,
            (
                ("min_area", "Minimum blob area (pixels)", 5, 10000),
                ("min_fill", "Minimum box fill ratio", 0.15, 0.95),
                ("min_aspect", "Minimum short-to-long side ratio", 0.1, 1.0),
                ("min_chroma", "Minimum dominant channel difference", 15, 180),
            ),
        )
        self.use_height = QCheckBox("Use a known object-center height above the floor")
        self.use_height.toggled.connect(self._edited)
        form.addRow(self.use_height)
        self.height_control = self._controls(
            form, (("height", "Assumed center height (m)", 0.0, 3.0),)
        )["height"]
        self.use_height.toggled.connect(self.height_control.setEnabled)
        form.addRow(
            label("Without a usable center-height assumption, detections report bearing only.")
        )
        page.setWidget(body)
        self.tabs.addTab(page, "Camera and detector")

    def _scene_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.scene_controls = self._controls(
            form,
            (
                ("light", "Lighting multiplier", 0.25, 1.5),
                ("noise", "RGB noise amplitude", 0, 40),
            ),
        )
        self.seed = QSpinBox()
        self.seed.setRange(0, 2**31 - 1)
        self.seed.valueChanged.connect(self._edited)
        form.addRow("Noise seed", self.seed)
        self.nav_blocks = QCheckBox("Use navigation obstacles as 0.65 m-tall visual obstructions")
        self.nav_blocks.toggled.connect(self._edited)
        form.addRow(self.nav_blocks)
        layout.addLayout(form)

        tables = QHBoxLayout()
        self.balls = self._objects(
            tables, "Balls", ("X (m)", "Y (m)", "Radius (m)", "Color"), (0.7, 2.5, 0.13, "Red")
        )
        self.blocks = self._objects(
            tables,
            "Obstructions",
            ("X (m)", "Y (m)", "Width (m)", "Depth (m)", "Height (m)"),
            astuple(DEMO_OCCLUDER),
        )
        layout.addLayout(tables, 1)
        actions = QHBoxLayout()
        button(actions, "Load demo scene", lambda: self.load(demo_vision()))
        button(
            actions,
            "Add demo occluder",
            lambda: self._add(self.blocks, astuple(DEMO_OCCLUDER)),
        )
        layout.addLayout(actions)
        self.tabs.addTab(page, "Virtual scene")

    def _objects(self, layout, name, headers, example):
        column = QVBoxLayout()
        column.addWidget(label(name))
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setStretchLastSection(True)
        table.itemChanged.connect(self._edited)
        column.addWidget(table)
        actions = QHBoxLayout()
        button(actions, "Add row", lambda: self._add(table, example))
        button(actions, "Remove selected", lambda: self._remove(table))
        column.addLayout(actions)
        layout.addLayout(column, 1)
        return table

    def _add(self, table, values):
        if table.rowCount() >= MAX_OBJECTS:
            self.status.setText("Limit is 32 total objects including navigation obstacles.")
            return
        row = table.rowCount()
        table.insertRow(row)
        for column, value in enumerate(values):
            table.setItem(row, column, QTableWidgetItem(str(value)))

    def _remove(self, table):
        if table.currentRow() >= 0:
            table.removeRow(table.currentRow())
            self._edited()

    @staticmethod
    def _rows(table):
        for row in range(table.rowCount()):
            yield tuple(table.item(row, col).text() for col in range(table.columnCount()))

    def scenario(self):
        try:
            return VisionScenario(
                Camera(**{key: control.value() for key, control in self.camera_controls.items()}),
                Detector(
                    self.color.currentIndex(),
                    **{key: control.value() for key, control in self.detector_controls.items()},
                ),
                tuple(
                    Ball(float(x), float(y), float(radius), COLORS.index(color.strip().title()))
                    for x, y, radius, color in self._rows(self.balls)
                ),
                tuple(Block(*map(float, row)) for row in self._rows(self.blocks)),
                **{key: control.value() for key, control in self.scene_controls.items()},
                seed=self.seed.value(),
                center_height_m=self.height_control.value()
                if self.use_height.isChecked()
                else None,
                navigation_obstacles=self.nav_blocks.isChecked(),
            )
        except (AttributeError, ValueError) as error:
            raise VisionError(
                "Use numbers for object dimensions and Red, Green or Blue for ball color."
            ) from error

    def load(self, scenario):
        self._loading = True
        for controls, source in (
            (self.camera_controls, scenario.camera),
            (self.detector_controls, scenario.detector),
            (self.scene_controls, scenario),
        ):
            for key, control in controls.items():
                control.setValue(getattr(source, key))
        self.color.setCurrentIndex(scenario.detector.color)
        self.seed.setValue(scenario.seed)
        self.nav_blocks.setChecked(scenario.navigation_obstacles)
        available = scenario.center_height_m is not None
        self.use_height.setChecked(available)
        self.height_control.setEnabled(available)
        self.height_control.setValue(scenario.center_height_m if available else 0.13)
        self.balls.setRowCount(0)
        for ball in scenario.balls:
            self._add(self.balls, (ball.x, ball.y, ball.radius, COLORS[ball.color]))
        self.blocks.setRowCount(0)
        for block in scenario.blocks:
            self._add(self.blocks, astuple(block))
        self._loading = False
        self._edited()

    def _edited(self, *_):
        if self._loading:
            return
        self._dirty = True
        self.result = None
        self.image.show_result(None)
        self.detections.clear()
        self._selection()
        self.status.setText("Capture a frame to apply the virtual scene.")

    def activate(self):
        if not self._activated:
            self._activated = True
            self.capture()
        else:
            self.refresh_pose()
        self.pose_timer.start()

    def refresh_pose(self):
        if not (
            self.isVisible()
            and self.follow.isChecked()
            and self.result
            and not self._dirty
            and not self.worker.pending
        ):
            return
        sim, last = self.navigation(), self.result.capture
        blocks = self._navigation_blocks(sim) if last.scenario.navigation_obstacles else ()
        if (sim.truth, sim.odometry, sim.ticks * DT, blocks) != (
            last.truth,
            last.odometry,
            last.time_s,
            last.navigation_blocks,
        ):
            self.capture()

    @staticmethod
    def _navigation_blocks(sim):
        return tuple(Block(b.x, b.y, b.width, b.height, 0.65) for b in sim.scenario.obstacles)

    def capture(self):
        if self._closing or self.worker.pending:
            return
        try:
            scene = self.scenario()
        except VisionError as error:
            self._failure(str(error))
            return
        sim = self.navigation()
        self.sequence += 1
        capture = Capture(
            self.sequence,
            sim.ticks * DT,
            sim.truth,
            sim.odometry,
            scene,
            self._navigation_blocks(sim) if scene.navigation_obstacles else (),
        )
        self._dirty = False
        if self.worker.start(capture):
            self.capture_button.setEnabled(False)
            self.preview_button.setEnabled(False)
            self.export_button.setEnabled(False)
            self.status.setText("Rendering and detecting in the local C++ worker…")

    def _failure(self, message):
        self._edited()
        self.capture_button.setEnabled(True)
        self.status.setText(message)

    def _display(self, result):
        self.capture_button.setEnabled(True)
        if self._dirty or self._closing:
            return
        self.result = result
        self.image.show_result(result)
        self.detections.blockSignals(True)
        self.detections.clear()
        self.detections.addItems(
            [f"Detection {i + 1}" for i in range(len(result.metadata["detections"]))]
        )
        self.detections.blockSignals(False)
        self._selection()
        d = result.metadata
        self.status.setText(
            f"SIMULATED · Frame {d['id']} · t={d['time_s']:.2f} s · {d['status']} · "
            f"render {d['render_ms']:.1f} ms · detect {d['detection_ms']:.2f} ms"
        )

    def _selected(self):
        index = self.detections.currentIndex()
        return self.result.metadata["detections"][index] if self.result and index >= 0 else None

    def _selection(self, *_):
        self.image.selected = self.detections.currentIndex()
        self.image.update()
        target = self._selected()
        self.preview_button.setEnabled(
            target is not None and target["world_m"] is not None and not self.worker.pending
        )
        self.export_button.setEnabled(self.result is not None and not self.worker.pending)
        if not self.result:
            self.report.clear()
            return
        m = self.result.metadata
        fx, fy, cx, cy = m["intrinsics"]
        text = []
        if target:
            u, v = target["pixel"]
            text += [
                f"Centroid  ({u:.1f}, {v:.1f}) px",
                f"Area  {target['area']} px  |  Shape quality {target['quality']:.2f}",
                f"Camera bearing  {degrees(target['bearing_rad']):+.1f}° (right +)",
            ]
            if target["world_m"] is None:
                text.append("Bearing only · metric position unavailable")
            else:
                x, y = target["world_m"]
                bx, by = target["body_m"]
                text += [
                    f"Estimated map  ({x:.2f}, {y:.2f}) m",
                    f"Estimated body  ({bx:.2f}, {by:.2f}) m",
                    f"±2 px sensitivity  {target['sensitivity_m']:.2f} m",
                ]
        else:
            text.append("No ball detected")
        text += [
            "",
            f"Pinhole fx/fy {fx:.1f}/{fy:.1f} px",
            f"Principal point ({cx:.1f}, {cy:.1f}) px",
            "",
            "Virtual ground truth (may be occluded)",
        ]
        for row in m["ground_truth"]:
            x, y = row["world_m"]
            text.append(f"{COLORS[row['color']]} ball  ({x:.2f}, {y:.2f}) m")
        self.report.setPlainText("\n".join(text))

    def _preview(self):
        target = self._selected()
        if target and target["world_m"] is not None:
            self.preview_requested.emit(tuple(target["world_m"]))

    def save_local(self):
        try:
            raw = scenario_to_json(self.scenario())
            if self.settings is None:
                raise VisionError("Local settings are unavailable.")
            self.settings.setValue(self.settings_key, raw)
            self.settings.sync()
            if self.settings.status() != self.settings.Status.NoError:
                raise VisionError("Could not save local vision settings.")
            self.status.setText("Saved virtual vision setup locally.")
        except VisionError as error:
            self.status.setText(str(error))

    def open_scenario(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open vision scenario", "", "JSON (*.json)")
        if path:
            try:
                with Path(path).open("rb") as stream:
                    self.load(scenario_from_json(stream.read(MAX_JSON + 1)))
            except (OSError, VisionError) as error:
                self.status.setText(str(error))

    def export_scenario(self):
        try:
            raw = scenario_to_json(self.scenario())
        except VisionError as error:
            self.status.setText(str(error))
            return
        self._export("vision-scenario.json", raw)

    def export_result(self):
        if self.result:
            result = self.result
            # Latency and observations describe the exact identified RGB frame.
            evidence = {
                "schema": "robot-vision-evidence/v1",
                "mode": "SIMULATED",
                "capture": asdict(result.capture),
                "observation": result.metadata,
                "selected_detection_index": self.detections.currentIndex(),
                "packed_rgb_sha256": hashlib.sha256(result.rgb).hexdigest(),
            }
            self._export("simulated-vision-observation.json", json.dumps(evidence, indent=2))

    def _export(self, filename, content):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export simulated vision data", filename, "JSON (*.json)"
        )
        if path:
            self.status.setText(
                "Exported simulated vision data."
                if save(path, content.encode("utf-8"))
                else "Export failed."
            )

    def stop(self):
        self._closing = True
        self.pose_timer.stop()
        self.worker.stop()
