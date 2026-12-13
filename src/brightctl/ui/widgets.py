from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..models.displays import Display
from .icons import themed_icon


class ComboBox(QComboBox):
    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().paintEvent(event)
        painter = QPainter(self)
        role = "secondary" if self.isEnabled() else "muted"
        pixmap = themed_icon("chevron-down", role, 12).pixmap(12, 12)
        height = pixmap.height() / pixmap.devicePixelRatio()
        painter.drawPixmap(
            self.width() - 20, int((self.height() - height) / 2), pixmap
        )
        painter.end()


class SpinStepper(QWidget):
    valueChanged = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.spin = QSpinBox(self)
        self.spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.spin.setKeyboardTracking(False)
        self.spin.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.spin.valueChanged.connect(self.valueChanged.emit)

        self._up = self._make_button("chevron-up", 1)
        self._down = self._make_button("chevron-down", -1)
        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(1)
        column.addWidget(self._up)
        column.addWidget(self._down)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self.spin, 1)
        layout.addLayout(column)
        self.refresh_icons()

    def _make_button(self, icon_name: str, direction: int) -> QToolButton:
        button = QToolButton(self)
        button.setObjectName("stepper-button")
        button.setFixedSize(20, 12)
        button.setIconSize(QSize(12, 12))
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(
            lambda: self.spin.setValue(
                self.spin.value() + direction * self.spin.singleStep()
            )
        )
        return button

    def refresh_icons(self) -> None:
        self._up.setIcon(themed_icon("chevron-up", "secondary", 12))
        self._down.setIcon(themed_icon("chevron-down", "secondary", 12))

    def setRange(self, minimum: int, maximum: int) -> None:  # noqa: N802
        self.spin.setRange(minimum, maximum)

    def setValue(self, value: int) -> None:  # noqa: N802
        self.spin.setValue(value)

    def value(self) -> int:
        return self.spin.value()

    def setSuffix(self, suffix: str) -> None:  # noqa: N802
        self.spin.setSuffix(suffix)


class IconButton(QToolButton):
    def __init__(
        self, icon_name: str, tooltip: str, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._icon_name = icon_name
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(32, 32)
        self.setIconSize(QSize(18, 18))
        self.refresh_icon()

    def refresh_icon(self) -> None:
        self.setIcon(themed_icon(self._icon_name, "secondary", 18))


class DeviceItem(QWidget):
    def __init__(self, display: Display, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self._icon = QLabel()
        self._icon.setFixedSize(22, 22)
        self._icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        name = QLabel(display.label)
        name.setProperty("role", "device-name")
        name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        subtitle = QLabel(display.subtitle)
        subtitle.setProperty("role", "device-sub")
        subtitle.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(1)
        text.addWidget(name)
        text.addWidget(subtitle)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(10)
        layout.addWidget(self._icon)
        layout.addLayout(text, 1)
        self.refresh_icon()

    def refresh_icon(self) -> None:
        self._icon.setPixmap(themed_icon("monitor", "secondary", 20).pixmap(20, 20))


class CardSection(QFrame):
    def __init__(
        self, title: str, count: int | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setProperty("card", True)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        title_label = QLabel(title)
        title_label.setProperty("role", "cardTitle")
        header.addWidget(title_label)
        if count is not None:
            badge = QLabel(f"{count} 项")
            badge.setProperty("role", "badge")
            header.addWidget(badge)
        header.addStretch(1)

        self._content = QVBoxLayout()
        self._content.setContentsMargins(0, 0, 0, 0)
        self._content.setSpacing(8)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 14)
        outer.setSpacing(10)
        outer.addLayout(header)
        outer.addLayout(self._content)

    def add_row(self, widget: QWidget) -> None:
        self._content.addWidget(widget)

    def add_layout(self, layout) -> None:
        self._content.addLayout(layout)


class ExpanderButton(QToolButton):
    def __init__(
        self, title: str, count: int, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._count = count
        self.setObjectName("expander")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setIconSize(QSize(16, 16))
        self.toggled.connect(lambda _checked: self._sync())
        self._sync()

    def _sync(self) -> None:
        name = "chevron-down" if self.isChecked() else "chevron-right"
        self.setIcon(themed_icon(name, "secondary", 16))
        self.setText(f"{self._title}（{self._count} 项）")

    def refresh_icon(self) -> None:
        self._sync()


class Placeholder(QFrame):
    def __init__(
        self,
        text: str,
        hint: str = "",
        icon_name: str = "monitor",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("card", True)

        icon = QLabel()
        icon.setPixmap(themed_icon(icon_name, "muted", 32).pixmap(32, 32))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel(text)
        title.setProperty("role", "secondary")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 28, 24, 28)
        layout.setSpacing(10)
        layout.addWidget(icon)
        layout.addWidget(title)
        if hint:
            hint_label = QLabel(hint)
            hint_label.setProperty("role", "muted")
            hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hint_label.setWordWrap(True)
            layout.addWidget(hint_label)
