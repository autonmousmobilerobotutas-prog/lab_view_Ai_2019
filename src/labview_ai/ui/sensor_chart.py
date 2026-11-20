"""Small Qt plot for a single telemetry channel with its own units."""

from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget


class SensorChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.samples = deque(maxlen=160)
        self.channel = ""
        self.unit = ""
        self.setMinimumHeight(150)
        self.setAccessibleName("Simulated sensor chart")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = self.palette().text().color()
        painter.setPen(color)
        rect = QRectF(72, 30, max(1, self.width() - 94), max(1, self.height() - 62))
        painter.drawText(QPointF(8, 18), f"SIMULATED · {self.channel} ({self.unit})")
        painter.drawRect(rect)
        if not self.samples:
            painter.drawText(
                rect, Qt.AlignmentFlag.AlignCenter, "Start simulation to plot readings"
            )
            return
        values = [(sample.elapsed_s, sample.values[self.channel]) for sample in self.samples]
        start, end = values[0][0], values[-1][0]
        minimum, maximum = min(y for _, y in values), max(y for _, y in values)
        pad = max(0.001, abs(maximum) * 0.02, (maximum - minimum) * 0.1)
        minimum, maximum = minimum - pad, maximum + pad
        painter.drawText(QPointF(8, rect.top() + 10), f"{maximum:.4g}")
        painter.drawText(QPointF(8, rect.bottom()), f"{minimum:.4g}")
        painter.drawText(
            QPointF(rect.left(), rect.bottom() + 20), f"{start:.2f}–{end:.2f} s elapsed"
        )
        points = QPolygonF(
            [
                QPointF(
                    rect.left() + rect.width() * (x - start) / max(0.001, end - start),
                    rect.bottom() - rect.height() * (y - minimum) / (maximum - minimum),
                )
                for x, y in values
            ]
        )
        painter.setPen(QPen(self.palette().highlight().color(), 2))
        if len(points) == 1:
            painter.drawEllipse(points[0], 2.5, 2.5)
        else:
            painter.drawPolyline(points)
