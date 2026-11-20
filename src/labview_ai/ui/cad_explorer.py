"""Local interactive mesh view with component links and no robot commands."""

from dataclasses import dataclass
from math import cos, sin
from pathlib import Path

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.cad import MAX_FACES, CadError, Mesh, load_mesh


@dataclass
class Part:
    path: Path
    component: str
    mesh: Mesh
    visible: bool = True


class MeshCanvas(QWidget):
    part_picked = Signal(int)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(320, 240)
        self.setAccessibleName("3D viewport. Left drag orbits; right drag pans; wheel zooms.")
        self.parts: list[Part] = []
        self.selected = -1
        self.marked: set[int] = set()
        self.show_origin = False
        self.center = (0.0, 0.0, 0.0)
        self.span = 1.0
        self._polygons = []
        self._press = None
        self.reset_camera()

    def reset_camera(self):
        self.yaw, self.pitch, self.zoom = 0.55, -0.40, 1.0
        self.pan = QPointF()
        self.update()

    def fit(self):
        axes = zip(*(point for part in self.parts for face in part.mesh.faces for point in face))
        bounds = [(min(axis), max(axis)) for axis in axes]
        self.center = tuple((low + high) / 2 for low, high in bounds)
        self.span = max((high - low for low, high in bounds), default=1.0) or 1.0
        self.reset_camera()

    def _transform(self, point, cy, sy, cp, sp):
        x, y, z = (value - origin for value, origin in zip(point, self.center))
        horizontal = x * cy - y * sy
        rotated = x * sy + y * cy
        return horizontal, z * cp - rotated * sp, rotated * cp + z * sp

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#101922"))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor("#a9bfd1"))
        if not self.parts:
            painter.drawText(
                self.rect(), Qt.AlignmentFlag.AlignCenter, "Import an approved CAD or mesh file"
            )
            return
        scale = min(self.width(), self.height()) * 0.64 * self.zoom / self.span
        origin = self.rect().center().toPointF() + self.pan
        cy, sy, cp, sp = cos(self.yaw), sin(self.yaw), cos(self.pitch), sin(self.pitch)
        projected = []
        for index, part in enumerate(self.parts):
            if not part.visible:
                continue
            for face in part.mesh.faces:
                points = [self._transform(point, cy, sy, cp, sp) for point in face]
                polygon = QPolygonF([origin + QPointF(x * scale, -y * scale) for x, y, _ in points])
                depth = sum(z for _, _, z in points) / 3
                shade = (points[1][0] - points[0][0]) * (points[2][1] - points[0][1])
                shade -= (points[2][0] - points[0][0]) * (points[1][1] - points[0][1])
                projected.append((depth, index, polygon, shade > 0))
        projected.sort(key=lambda face: face[0])
        self._polygons = projected
        for _, index, polygon, lit in projected:
            color = QColor(
                "#70d4ff" if index == self.selected else "#d69455" if index in self.marked else "#658da7"
            )
            painter.setBrush(color if lit else color.darker(135))
            painter.setPen(QPen(color.darker(145), 0.4))
            painter.drawPolygon(polygon)
        axis_origin = QPointF(38, self.height() - 38)
        for i, (name, color) in enumerate(zip("XYZ", ("#ff7373", "#77db98", "#76aeff"))):
            unit = tuple(value + (i == j) for j, value in enumerate(self.center))
            x, y, _ = self._transform(unit, cy, sy, cp, sp)
            target = axis_origin + QPointF(x * 26, -y * 26)
            painter.setPen(QPen(QColor(color), 2))
            painter.drawLine(axis_origin, target)
            painter.drawText(target + QPointF(2, -2), name)
        if self.show_origin:
            x, y, _ = self._transform((0, 0, 0), cy, sy, cp, sp)
            marker = origin + QPointF(x * scale, -y * scale)
            painter.setPen(QPen(QColor("#e8eefa"), 1.5))
            painter.drawEllipse(marker, 4, 4)
            painter.drawText(marker + QPointF(7, -7), "Robot origin")

    def mousePressEvent(self, event):
        self._press = self._last = event.position()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._press is None:
            return
        delta = event.position() - self._last
        self._last = event.position()
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.yaw += delta.x() * 0.012
            self.pitch += delta.y() * 0.012
        elif event.buttons() & (Qt.MouseButton.RightButton | Qt.MouseButton.MiddleButton):
            self.pan += delta
        self.update()

    def mouseReleaseEvent(self, event):
        if (
            self._press is not None
            and event.button() == Qt.MouseButton.LeftButton
            and (event.position() - self._press).manhattanLength() < 4
        ):
            for _, index, polygon, _ in reversed(self._polygons):
                if index < len(self.parts) and self.parts[index].visible and polygon.containsPoint(
                    event.position(), Qt.FillRule.OddEvenFill
                ):
                    self.part_picked.emit(index)
                    break
        self._press = None

    def wheelEvent(self, event):
        self.zoom = max(0.15, min(12.0, self.zoom * 1.15 ** (event.angleDelta().y() / 120)))
        self.update()
        event.accept()


class CadExplorer(QDialog):
    component_requested = Signal(str)

    def __init__(self, component: str, name: str, parent=None, *, components=None):
        super().__init__(parent)
        self.setWindowTitle("Local 3D component explorer")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(1040, 660)
        layout = QVBoxLayout(self)
        heading = QLabel("Local geometry preview · installed placement unverified")
        heading.setObjectName("app_title")
        layout.addWidget(heading)
        actions = QHBoxLayout()
        self.component = QComboBox()
        for key, title in (components or {component: name}).items():
            self.component.addItem(title, key)
        self.component.setCurrentIndex(self.component.findData(component))
        actions.addWidget(self.component, 1)
        button = QPushButton("Import local CAD / mesh")
        button.clicked.connect(self._browse)
        actions.addWidget(button)
        self.reset = QPushButton("Reset camera")
        actions.addWidget(self.reset)
        layout.addLayout(actions)
        split = QSplitter()
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Component / imported assets"])
        self.tree.setAccessibleName("Component hierarchy and visibility")
        split.addWidget(self.tree)
        self.canvas = MeshCanvas()
        split.addWidget(self.canvas)
        split.setSizes([270, 760])
        layout.addWidget(split, 1)
        self.status = QLabel("No model loaded. Dimensions and assembly placements are Unknown.")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.details_button = QPushButton("Open selected component details")
        self.details_button.setEnabled(False)
        self.details_button.clicked.connect(self._open_component)
        layout.addWidget(self.details_button)
        self.tree.itemChanged.connect(self._visibility)
        self.tree.currentItemChanged.connect(self._selection)
        self.canvas.part_picked.connect(self._pick)
        self.reset.clicked.connect(self.canvas.reset_camera)
        self._groups = {}
        self._items = []

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import approved local file", "", "Geometry (*.stl *.obj *.step *.stp)"
        )
        if path:
            self.import_path(path)

    def import_path(self, path):
        try:
            mesh = load_mesh(path)
            if (
                sum(len(part.mesh.faces) for part in self.canvas.parts) + len(mesh.faces)
                > MAX_FACES
            ):
                raise CadError(
                    "Scene exceeds 20,000 triangles. Open a new viewer or simplify the file."
                )
        except CadError as exc:
            self.status.setText(str(exc))
            return False
        key = self.component.currentData()
        if key not in self._groups:
            self._groups[key] = QTreeWidgetItem(self.tree, [self.component.currentText()])
        group = self._groups[key]
        index = len(self.canvas.parts)
        file = Path(path)
        self.canvas.parts.append(Part(file, key, mesh))
        item = QTreeWidgetItem(group, [file.name])
        self._items.append(item)
        item.setData(0, Qt.ItemDataRole.UserRole, index)
        item.setCheckState(0, Qt.CheckState.Checked)
        group.setExpanded(True)
        self.tree.setCurrentItem(item)
        self.canvas.fit()
        return True

    def _visibility(self, item, _):
        index = item.data(0, Qt.ItemDataRole.UserRole)
        if index is not None:
            self.canvas.parts[index].visible = item.checkState(0) == Qt.CheckState.Checked
            self.canvas.update()

    def _selection(self, item, _):
        index = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        self.details_button.setEnabled(index is not None)
        self.canvas.selected = -1 if index is None else index
        self.canvas.update()
        if index is not None:
            part = self.canvas.parts[index]
            self.status.setText(
                f"Local file: {part.path.name} · {len(part.mesh.faces)} triangles. "
                "Authoritative dimensions and installed placement: Unknown."
            )

    def _pick(self, index):
        self.tree.setCurrentItem(self._items[index])

    def _open_component(self):
        if self.canvas.selected >= 0:
            self.component_requested.emit(self.canvas.parts[self.canvas.selected].component)
