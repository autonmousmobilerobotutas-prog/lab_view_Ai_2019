"""Top-down map of the virtual arena."""

from math import cos, sin

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget


class NavigationMap(QWidget):
    selected = Signal(float, float)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 145)
        self.setAccessibleName(
            "Simulated arena map. Click to add a waypoint, obstacle, or start pose."
        )
        self.sim = None
        self.vision_preview = None

    def _layout(self):
        scenario = self.sim.scenario
        scale = min(
            (self.width() - 48) / scenario.width_m, (self.height() - 40) / scenario.height_m
        )
        w, h = scenario.width_m * scale, scenario.height_m * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h), scale

    def mousePressEvent(self, event):
        if self.sim is None or event.button() != Qt.MouseButton.LeftButton:
            return
        rect, scale = self._layout()
        if rect.contains(event.position()):
            self.selected.emit(
                (event.position().x() - rect.left()) / scale,
                (rect.bottom() - event.position().y()) / scale,
            )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#101b2a"))
        if self.sim is None:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        sim = self.sim
        rect, scale = self._layout()

        def point(x, y):
            return QPointF(rect.left() + x * scale, rect.bottom() - y * scale)

        painter.fillRect(rect, QColor("#162637"))
        painter.setPen(QPen(QColor("#304551"), 1))
        for x in range(1, int(sim.scenario.width_m) + 1):
            painter.drawLine(point(x, 0), point(x, sim.scenario.height_m))
        for y in range(1, int(sim.scenario.height_m) + 1):
            painter.drawLine(point(0, y), point(sim.scenario.width_m, y))
        painter.setPen(QPen(QColor("#6f879b"), 1.4))
        painter.drawRect(rect)
        painter.drawText(rect.bottomLeft() + QPointF(0, 15), "0, 0")
        painter.drawText(rect.bottomRight() + QPointF(-24, 15), "+X")
        painter.drawText(rect.topLeft() + QPointF(-21, 0), "+Y")
        for box in sim.scenario.obstacles:
            area = QRectF(point(box.x, box.y + box.height), point(box.x + box.width, box.y))
            painter.fillRect(area, QColor("#663d43"))
            painter.setPen(QPen(QColor("#db8d83"), 1.4))
            painter.drawRect(area)

        def trail(positions, color, width, style=Qt.PenStyle.SolidLine):
            painter.setPen(QPen(QColor(color), width, style))
            painter.drawPolyline(QPolygonF([point(*p) for p in positions]))

        trail((sim.route_origin, *sim.route), "#b59ae2", 1.6, Qt.PenStyle.DotLine)
        trail(sim.truth_trace, "#55dbde", 2.8)
        trail(sim.odom_trace, "#ffc97a", 1.3, Qt.PenStyle.DashLine)
        painter.setPen(QPen(QColor("#d9c2f7"), 1.6))
        for i, xy in enumerate(sim.scenario.waypoints, 1):
            mark = point(*xy)
            painter.drawEllipse(mark, 5, 5)
            painter.drawText(mark + QPointF(8, -6), str(i))

        truth = point(*sim.truth.xy)
        radius = sim.scenario.footprint_m * scale
        painter.setPen(QPen(QColor("#55dbde"), 2))
        painter.drawEllipse(truth, radius, radius)
        painter.drawLine(
            truth,
            truth + QPointF(-sin(sim.truth.heading) * radius, -cos(sim.truth.heading) * radius),
        )
        estimate = point(*sim.odometry.xy)
        painter.setPen(QPen(QColor("#ffc97a"), 1.5))
        painter.drawEllipse(estimate, 3, 3)
        painter.drawLine(
            estimate,
            estimate
            + QPointF(
                -sin(sim.odometry.heading) * radius * 0.7, -cos(sim.odometry.heading) * radius * 0.7
            ),
        )
        if self.vision_preview is not None:
            x, y = self.vision_preview
            mark = point(x, y)
            painter.setPen(QPen(QColor("#6cf0ad"), 2))
            if rect.contains(mark):
                painter.drawEllipse(mark, 8, 8)
                painter.drawLine(mark + QPointF(-12, 0), mark + QPointF(12, 0))
                painter.drawLine(mark + QPointF(0, -12), mark + QPointF(0, 12))
            painter.drawText(rect.topLeft() + QPointF(8, 17), f"Simulated vision estimate ({x:.2f}, {y:.2f}) m")
