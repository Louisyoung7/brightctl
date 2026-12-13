from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from .icons import themed_icon

_FADE_IN_MS = 160
_FADE_OUT_MS = 200


class Toast(QWidget):
    def __init__(
        self,
        parent: QWidget,
        text: str,
        kind: str = "info",
        duration: int = 3000,
    ) -> None:
        super().__init__(
            parent,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
        self._duration = duration

        frame = QFrame(self)
        frame.setObjectName("toast")
        frame.setProperty("kind", kind)
        frame.setMaximumWidth(380)
        shadow = QGraphicsDropShadowEffect(frame)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 70))
        frame.setGraphicsEffect(shadow)

        icon_name = {"success": "check", "error": "alert"}.get(kind, "monitor")
        icon_role = {"success": "accent", "error": "danger"}.get(kind, "secondary")
        icon = QLabel()
        icon.setPixmap(themed_icon(icon_name, icon_role, 16).pixmap(16, 16))
        icon.setFixedSize(16, 16)

        label = QLabel(text)
        label.setProperty("role", "toast-text")
        label.setWordWrap(True)
        label.setMaximumWidth(320)
        label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )

        row = QHBoxLayout(frame)
        row.setContentsMargins(12, 10, 14, 10)
        row.setSpacing(10)
        row.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(label, 1)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.addWidget(frame)

        self._fade_in = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_in.setDuration(_FADE_IN_MS)
        self._fade_in.setStartValue(0.0)
        self._fade_in.setEndValue(1.0)
        self._fade_in.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._fade_out = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_out.setDuration(_FADE_OUT_MS)
        self._fade_out.setEasingCurve(QEasingCurve.Type.InCubic)
        self._fade_out.finished.connect(self.hide)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)

    def present(self) -> None:
        self.adjustSize()
        self._place()
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self._fade_in.start()
        self._timer.start(self._duration)

    def dismiss(self) -> None:
        self._timer.stop()
        self._fade_out.stop()
        self._fade_out.setStartValue(self.windowOpacity())
        self._fade_out.setEndValue(0.0)
        self._fade_out.start()

    def _place(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        margin = 20
        origin = parent.mapToGlobal(QPoint(0, 0))
        x = origin.x() + parent.width() - self.width() - margin
        y = origin.y() + parent.height() - self.height() - margin - 28
        screen = self.screen()
        if screen is not None:
            area = screen.availableGeometry()
            x = max(area.left(), x)
            y = max(area.top(), y)
        self.move(x, y)
