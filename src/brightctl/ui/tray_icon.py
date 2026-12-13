from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap


def make_app_icon(size: int = 64) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    center = QPointF(size / 2, size / 2)
    color = QColor("#f5a623")
    painter.setBrush(color)
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(center, size * 0.17, size * 0.17)

    pen = QPen(color, size * 0.07)
    pen.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    for step in range(8):
        angle = math.radians(step * 45)
        inner = size * 0.29
        outer = size * 0.40
        painter.drawLine(
            QPointF(
                center.x() + inner * math.cos(angle),
                center.y() + inner * math.sin(angle),
            ),
            QPointF(
                center.x() + outer * math.cos(angle),
                center.y() + outer * math.sin(angle),
            ),
        )
    painter.end()
    return QIcon(pixmap)
