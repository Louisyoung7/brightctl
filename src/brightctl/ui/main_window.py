from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..backends.base import MonitorBackend
from ..models import catalog
from ..models.displays import Display
from ..models.vcp import Capabilities, VcpFeature, VcpReading
from ..services import autostart
from ..services.hotplug import HotplugMonitor
from ..services.presets import Preset, PresetStore
from ..services.updates import UpdateChecker
from ..services.worker import DeviceWorker
from .control_rows import ContinuousRow, EnumRow, ReadOnlyRow
from .tray_icon import make_app_icon


class MainWindow(QMainWindow):
    def __init__(self, backend: MonitorBackend, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._worker = DeviceWorker(backend, self)
        self._presets = PresetStore()
        self._pending_apply: Preset | None = None
        self._current: Display | None = None
        self._rows: dict[int, QWidget] = {}
        self._quitting = False
        self._tray: QSystemTrayIcon | None = None
        self._updates: UpdateChecker | None = None
        self._signature: tuple | None = None
        self._force_reload = False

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

        self._preset_combo = QComboBox()
        self._preset_combo.setMinimumWidth(160)
        self._preset_apply = QPushButton("应用")
        self._preset_save = QPushButton("保存当前…")
        self._preset_delete = QPushButton("删除")
        self._preset_apply.clicked.connect(self._apply_preset)
        self._preset_save.clicked.connect(self._save_preset)
        self._preset_delete.clicked.connect(self._delete_preset)

        preset_bar = QHBoxLayout()
        preset_bar.setContentsMargins(8, 8, 8, 0)
        preset_bar.addWidget(QLabel("预设"))
        preset_bar.addWidget(self._preset_combo, 1)
        preset_bar.addWidget(self._preset_apply)
        preset_bar.addWidget(self._preset_save)
        preset_bar.addWidget(self._preset_delete)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addLayout(preset_bar)
        right_layout.addWidget(self._scroll, 1)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._device_list)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)
        self._refresh_presets()

        refresh_action = QAction("刷新参数", self)
        refresh_action.setShortcut(QKeySequence.Refresh)
        refresh_action.triggered.connect(self._refresh_current)
        redetect_action = QAction("重新检测显示器", self)
        redetect_action.triggered.connect(self._redetect)
        quit_action = QAction("退出", self)
        quit_action.setShortcut(QKeySequence.Quit)
        quit_action.triggered.connect(self._quit)

        menu = self.menuBar().addMenu("文件")
        menu.addAction(refresh_action)
        menu.addAction(redetect_action)
        menu.addSeparator()
        menu.addAction(quit_action)

        self._autostart_action = QAction("开机自动启动", self)
        self._autostart_action.setCheckable(True)
        self._autostart_action.setChecked(autostart.is_enabled())
        self._autostart_action.toggled.connect(self._on_autostart_toggled)
        check_update_action = QAction("检查更新…", self)
        check_update_action.triggered.connect(self._check_updates)

        settings_menu = self.menuBar().addMenu("设置")
        settings_menu.addAction(self._autostart_action)
        settings_menu.addSeparator()
        settings_menu.addAction(check_update_action)

        self._hotplug = HotplugMonitor(self)
        self._hotplug.connector_changed.connect(self._on_hotplug)
        self._hotplug_timer = QTimer(self)
        self._hotplug_timer.setSingleShot(True)
        self._hotplug_timer.setInterval(1500)
        self._hotplug_timer.timeout.connect(self._on_hotplug_settled)
        self._hotplug.start()
        self._setup_tray()

        self._show_placeholder("正在检测显示器…")
        self.statusBar().showMessage("正在检测显示器…")

        self._worker.detected.connect(self._on_detected)
        self._worker.loaded.connect(self._on_loaded)
        self._worker.write_finished.connect(self._on_write_finished)
        self._worker.apply_finished.connect(self._on_apply_finished)
        self._worker.values_ready.connect(self._on_values_ready)
        self._worker.failed.connect(self._on_failed)

        self._restore_geometry()
        self._worker.start()
        self._worker.request_detect()

    def _on_detected(self, displays: list[Display]) -> None:
        signature = tuple(
            (display.bus, display.connector, display.manufacturer, display.model, display.serial)
            for display in displays
        )
        if signature == self._signature and not self._force_reload:
            self.statusBar().showMessage("显示器列表无变化", 2000)
            return
        self._signature = signature
        self._force_reload = False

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
            self._refresh_presets()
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
        self._refresh_presets()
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

    def _refresh_presets(self) -> None:
        self._preset_combo.clear()
        presets = self._presets.for_display(self._current) if self._current else []
        for preset in presets:
            self._preset_combo.addItem(preset.name, preset)
        if not presets:
            self._preset_combo.addItem("（无预设）", None)
        self._preset_combo.setEnabled(bool(presets))
        self._preset_apply.setEnabled(bool(presets))
        self._preset_delete.setEnabled(bool(presets))
        self._preset_save.setEnabled(self._current is not None)

    def _snapshot(self) -> dict[int, int]:
        values: dict[int, int] = {}
        for code, row in self._rows.items():
            if isinstance(row, (ContinuousRow, EnumRow)):
                value = row.value()
                if value is not None:
                    values[code] = int(value)
        return values

    def _save_preset(self) -> None:
        if self._current is None:
            return
        values = self._snapshot()
        if not values:
            self.statusBar().showMessage("当前没有可保存的可调控件", 4000)
            return
        name, accepted = QInputDialog.getText(self, "保存预设", "预设名称：")
        name = name.strip()
        if not accepted or not name:
            return
        self._presets.save(name, self._current, values)
        self._refresh_presets()
        index = self._preset_combo.findText(name)
        if index >= 0:
            self._preset_combo.setCurrentIndex(index)
        self.statusBar().showMessage(f"预设「{name}」已保存（{len(values)} 项）", 4000)

    def _apply_preset(self) -> None:
        preset: Preset | None = self._preset_combo.currentData()
        if preset is None or self._current is None:
            return
        self._pending_apply = preset
        self.statusBar().showMessage(f"正在应用预设「{preset.name}」…")
        self._worker.request_apply(self._current, preset.values)

    def _on_apply_finished(self, ok: bool, message: str) -> None:
        preset, self._pending_apply = self._pending_apply, None
        if not ok:
            self.statusBar().showMessage(f"预设应用失败：{message}", 6000)
            return
        name = preset.name if preset else "预设"
        self.statusBar().showMessage(f"预设「{name}」已应用", 4000)
        if preset is not None and self._current is not None:
            self._worker.request_read(self._current, list(preset.values))

    def _on_values_ready(self, display: Display, readings: dict[int, VcpReading]) -> None:
        if self._current is None or display.bus != self._current.bus:
            return
        for code, reading in readings.items():
            row = self._rows.get(code)
            if isinstance(row, (ContinuousRow, EnumRow)):
                row.set_value(reading.value)

    def _delete_preset(self) -> None:
        preset: Preset | None = self._preset_combo.currentData()
        if preset is None or self._current is None:
            return
        answer = QMessageBox.question(
            self,
            "删除预设",
            f"确定删除预设「{preset.name}」？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self._presets.delete(preset.name, self._current)
        self._refresh_presets()
        self.statusBar().showMessage(f"预设「{preset.name}」已删除", 4000)

    def _on_autostart_toggled(self, enabled: bool) -> None:
        try:
            autostart.set_enabled(enabled)
        except OSError as exc:
            self._autostart_action.blockSignals(True)
            self._autostart_action.setChecked(not enabled)
            self._autostart_action.blockSignals(False)
            QMessageBox.warning(self, "开机自启", f"写入自启项失败：{exc}")
            return
        self.statusBar().showMessage("已开启开机自启" if enabled else "已关闭开机自启", 4000)

    def _check_updates(self) -> None:
        if self._updates is None:
            self._updates = UpdateChecker(__version__, self)
            self._updates.update_available.connect(self._on_update_available)
            self._updates.up_to_date.connect(self._on_up_to_date)
            self._updates.check_failed.connect(self._on_update_failed)
        self.statusBar().showMessage("正在检查更新…")
        self._updates.check()

    def _on_update_available(self, version: str, url: str) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("发现新版本")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(f"发现新版本 {version}（当前 {__version__}）")
        open_button = box.addButton("打开下载页", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("以后再说", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is open_button:
            QDesktopServices.openUrl(QUrl(url))

    def _on_up_to_date(self, version: str) -> None:
        QMessageBox.information(self, "检查更新", f"已是最新版本（{version}）。")

    def _on_update_failed(self, message: str) -> None:
        QMessageBox.warning(self, "检查更新", message)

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

    def _on_hotplug(self) -> None:
        self._hotplug_timer.start()

    def _on_hotplug_settled(self) -> None:
        self._force_reload = True
        self.statusBar().showMessage("检测到显示接口变化，正在刷新…")
        self._worker.request_detect()

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self._tray = QSystemTrayIcon(make_app_icon(), self)
        self._tray.setToolTip("Brightctl")
        menu = QMenu(self)
        show_action = menu.addAction("显示窗口")
        show_action.triggered.connect(self._show_from_tray)
        refresh_action = menu.addAction("刷新参数")
        refresh_action.triggered.connect(self._refresh_current)
        menu.addSeparator()
        quit_action = menu.addAction("退出")
        quit_action.triggered.connect(self._quit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._show_from_tray()

    def _show_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit(self) -> None:
        self._quitting = True
        self.close()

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
        if self._tray is not None and not self._quitting:
            self.hide()
            event.ignore()
            return
        QSettings().setValue("window/geometry", self.saveGeometry())
        self._worker.shutdown()
        self._hotplug.stop()
        if self._tray is not None:
            self._tray.hide()
        super().closeEvent(event)


def readings_text(reading: VcpReading) -> str:
    if reading.kind == "C":
        return f"{reading.value} / {reading.maximum or '?'}"
    if reading.kind in ("SNC", "CNC", "T"):
        return f"0x{reading.value:02X}"
    return str(reading.value)
