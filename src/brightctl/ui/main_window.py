from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..backends.base import MonitorBackend
from ..models import catalog
from ..models.displays import Display
from ..models.vcp import Capabilities, VcpFeature, VcpReading
from ..services.worker import DeviceWorker
from .control_rows import ContinuousRow, EnumRow, ReadOnlyRow


class MainWindow(QMainWindow):
    def __init__(self, backend: MonitorBackend, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._worker = DeviceWorker(backend, self)
        self._current: Display | None = None
        self._rows: dict[int, QWidget] = {}

        self.setWindowTitle("Brightctl")
        self.resize(780, 560)

        self._device_list = QListWidget()
        self._device_list.setMaximumWidth(250)
        self._device_list.currentItemChanged.connect(self._on_device_changed)

        self._panel = QWidget()
        self._panel_layout = QVBoxLayout(self._panel)
        self._panel_layout.setAlignment(Qt.AlignTop)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setWidget(self._panel)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._device_list)
        splitter.addWidget(self._scroll)
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)

        refresh_action = QAction("刷新参数", self)
        refresh_action.setShortcut(QKeySequence.Refresh)
        refresh_action.triggered.connect(self._refresh_current)
        redetect_action = QAction("重新检测显示器", self)
        redetect_action.triggered.connect(self._redetect)
        quit_action = QAction("退出", self)
        quit_action.setShortcut(QKeySequence.Quit)
        quit_action.triggered.connect(self.close)

        menu = self.menuBar().addMenu("文件")
        menu.addAction(refresh_action)
        menu.addAction(redetect_action)
        menu.addSeparator()
        menu.addAction(quit_action)

        self._show_placeholder("正在检测显示器…")
        self.statusBar().showMessage("正在检测显示器…")

        self._worker.detected.connect(self._on_detected)
        self._worker.loaded.connect(self._on_loaded)
        self._worker.write_finished.connect(self._on_write_finished)
        self._worker.failed.connect(self._on_failed)

        self._restore_geometry()
        self._worker.start()
        self._worker.request_detect()

    def _on_detected(self, displays: list[Display]) -> None:
        previous_bus = self._current.bus if self._current else None
        self._current = None
        self._device_list.clear()
        self._clear_panel()

        for display in displays:
            item = QListWidgetItem(f"{display.label}\n{display.subtitle}")
            item.setData(Qt.UserRole, display)
            self._device_list.addItem(item)

        if not displays:
            self._show_placeholder("未发现支持 DDC/CI 的显示器")
            self.statusBar().showMessage("未发现支持 DDC/CI 的显示器")
            return

        self.statusBar().showMessage(f"发现 {len(displays)} 台显示器")
        row = 0
        if previous_bus is not None:
            for index in range(self._device_list.count()):
                item = self._device_list.item(index)
                if item.data(Qt.UserRole).bus == previous_bus:
                    row = index
                    break
        self._device_list.setCurrentRow(row)

    def _on_device_changed(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        if current is None:
            return
        display: Display = current.data(Qt.UserRole)
        self._current = display
        self._clear_panel()
        self._show_placeholder("正在读取显示器参数…")
        self.statusBar().showMessage(f"正在读取 {display.label}…")
        self._worker.request_load(display)

    def _on_loaded(
        self, display: Display, caps: Capabilities, readings: dict[int, VcpReading]
    ) -> None:
        if self._current is None or display.bus != self._current.bus:
            return
        self._clear_panel()

        features = sorted(caps.features, key=lambda feature: catalog.sort_key(feature.code))
        if not features:
            self._show_placeholder("该显示器未报告可控制的特性")
            return

        missing = 0
        for feature in features:
            reading = readings.get(feature.code)
            if reading is None:
                missing += 1
                continue
            row = self._build_row(feature, reading)
            row.setToolTip(f"VCP 0x{feature.code:02X} · {feature.name}")
            self._rows[feature.code] = row
            self._panel_layout.addWidget(row)
        self._panel_layout.addStretch(1)

        if not self._rows:
            self._show_placeholder("显示器没有返回可读特性（F5 重试）")
            return

        message = f"{display.label} · MCCS {caps.mccs_version or '?'} · {len(self._rows)} 项可调"
        if missing:
            message += f" · {missing} 项无响应（F5 重试）"
        self.statusBar().showMessage(message)

    def _build_row(self, feature: VcpFeature, reading: VcpReading) -> QWidget:
        code = feature.code
        name = catalog.feature_name(code, feature.name)

        if catalog.is_readonly(code):
            if reading.kind == "C":
                unit = catalog.unit_for(code)
                text = f"{reading.value} {unit}".strip()
            else:
                text = readings_text(reading)
            return ReadOnlyRow(name, text)
        if reading.kind == "C":
            row = ContinuousRow(
                name,
                catalog.unit_for(code),
                reading.value,
                reading.maximum or 100,
            )
        elif feature.values:
            row = EnumRow(
                name,
                [(value.value, value.name) for value in feature.values],
                reading.value,
            )
        else:
            return ReadOnlyRow(name, readings_text(reading))
        row.valueCommitted.connect(
            lambda value, feature_code=code: self._commit(feature_code, value)
        )
        return row

    def _commit(self, code: int, value: int) -> None:
        if self._current is None:
            return
        self.statusBar().showMessage(f"正在写入 VCP 0x{code:02X} = {value}…")
        self._worker.request_write(self._current, code, value)

    def _on_write_finished(self, code: int, ok: bool, message: str) -> None:
        if ok:
            self.statusBar().showMessage(f"VCP 0x{code:02X} 已更新", 3000)
        else:
            self.statusBar().showMessage(f"VCP 0x{code:02X} 设置失败：{message}", 6000)

    def _on_failed(self, message: str) -> None:
        self.statusBar().showMessage(f"操作失败：{message}", 6000)

    def _refresh_current(self) -> None:
        if self._current is None:
            return
        self._clear_panel()
        self._show_placeholder("正在读取显示器参数…")
        self.statusBar().showMessage(f"正在刷新 {self._current.label}…")
        self._worker.request_load(self._current)

    def _redetect(self) -> None:
        self.statusBar().showMessage("正在重新检测显示器…")
        self._worker.request_detect()

    def _clear_panel(self) -> None:
        while self._panel_layout.count():
            item = self._panel_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._rows.clear()

    def _show_placeholder(self, text: str) -> None:
        label = QLabel(text)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("color: palette(mid);")
        label.setContentsMargins(0, 24, 0, 24)
        self._panel_layout.addWidget(label)
        self._panel_layout.addStretch(1)

    def _restore_geometry(self) -> None:
        geometry = QSettings().value("window/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        QSettings().setValue("window/geometry", self.saveGeometry())
        self._worker.shutdown()
        super().closeEvent(event)


def readings_text(reading: VcpReading) -> str:
    if reading.kind == "C":
        return f"{reading.value} / {reading.maximum or '?'}"
    if reading.kind in ("SNC", "CNC", "T"):
        return f"0x{reading.value:02X}"
    return str(reading.value)
