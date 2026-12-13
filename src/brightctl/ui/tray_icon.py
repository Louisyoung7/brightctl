from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap


def make_app_icon(size: int = 256) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    margin = size * 0.04
    rect = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)
    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    gradient.setColorAt(0.0, QColor("#ffbe4d"))
    gradient.setColorAt(1.0, QColor("#e08b12"))
    painter.setBrush(gradient)
    painter.setPen(Qt.PenStyle.NoPen)
    radius = size * 0.22
    painter.drawRoundedRect(rect, radius, radius)

    pen = QPen(QColor("#1f1f22"), size * 0.052)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    body = QRectF(size * 0.24, size * 0.28, size * 0.52, size * 0.34)
    painter.drawRoundedRect(body, size * 0.05, size * 0.05)
    painter.drawLine(QPointF(size * 0.5, size * 0.62), QPointF(size * 0.5, size * 0.71))
    painter.drawLine(QPointF(size * 0.37, size * 0.72), QPointF(size * 0.63, size * 0.72))
    painter.end()
    return QIcon(pixmap)
