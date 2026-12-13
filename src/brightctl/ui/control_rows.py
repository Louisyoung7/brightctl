from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSlider,
    QWidget,
)

from .widgets import ComboBox, SpinStepper

DEBOUNCE_MS = 120
NAME_WIDTH = 140


def _title_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("role", "row-name")
    label.setFixedWidth(NAME_WIDTH)
    return label


class ContinuousRow(QWidget):
    valueCommitted = Signal(int)

    def __init__(
        self, name: str, unit: str, value: int, maximum: int, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        maximum = maximum if maximum > 0 else 100
        self._dirty = False
        self._syncing = False
        self._pending = value

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(0, maximum)
        self._slider.setValue(value)

        self._stepper = SpinStepper()
        self._spin = self._stepper.spin
        self._spin.setRange(0, maximum)
        self._spin.setValue(value)
        self._spin.setSuffix(f" {unit}" if unit else "")
        self._spin.setFixedWidth(78)
        self._spin.setKeyboardTracking(False)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(DEBOUNCE_MS)
        self._timer.timeout.connect(self._flush)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(_title_label(name))
        layout.addWidget(self._slider, 1)
        layout.addWidget(self._stepper)

        self._slider.valueChanged.connect(self._on_slider)
        self._spin.valueChanged.connect(self._on_spin)
        self._slider.sliderReleased.connect(self._flush)
        self._spin.editingFinished.connect(self._flush)

    def _on_slider(self, value: int) -> None:
        if self._syncing:
            return
        self._syncing = True
        self._spin.setValue(value)
        self._syncing = False
        self._schedule(value)

    def _on_spin(self, value: int) -> None:
        if self._syncing:
            return
        self._syncing = True
        self._slider.setValue(value)
        self._syncing = False
        self._schedule(value)

    def _schedule(self, value: int) -> None:
        self._pending = value
        self._dirty = True
        self._timer.start()

    def _flush(self) -> None:
        if not self._dirty:
            return
        self._timer.stop()
        self._dirty = False
        self.valueCommitted.emit(self._pending)

    def value(self) -> int:
        return self._slider.value()

    def set_value(self, value: int) -> None:
        value = max(self._slider.minimum(), min(self._slider.maximum(), value))
        self._timer.stop()
        self._dirty = False
        self._pending = value
        self._syncing = True
        self._slider.setValue(value)
        self._spin.setValue(value)
        self._syncing = False

    def refresh_icons(self) -> None:
        self._stepper.refresh_icons()


class EnumRow(QWidget):
    valueCommitted = Signal(int)

    def __init__(
        self,
        name: str,
        values: list[tuple[int, str]],
        current: int,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._combo = ComboBox()
        for value, label in values:
            self._combo.addItem(label, value)
        index = self._combo.findData(current)
        if index < 0:
            self._combo.addItem(f"0x{current:02X}", current)
            index = self._combo.count() - 1
        self._combo.setCurrentIndex(index)
        self._combo.activated.connect(self._on_activated)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_title_label(name))
        layout.addWidget(self._combo, 1)

    def _on_activated(self, _index: int) -> None:
        self.valueCommitted.emit(self._combo.currentData())

    def value(self) -> int:
        return self._combo.currentData()

    def set_value(self, value: int) -> None:
        index = self._combo.findData(value)
        if index < 0:
            self._combo.addItem(f"0x{value:02X}", value)
            index = self._combo.count() - 1
        self._combo.setCurrentIndex(index)


class ReadOnlyRow(QWidget):
    def __init__(self, name: str, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        value_label = QLabel(text)
        value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_title_label(name))
        layout.addWidget(value_label, 1)
