from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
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
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..backends.base import MonitorBackend
from ..models import catalog
from ..models.displays import Display
from ..models.vcp import Capabilities, VcpFeature, VcpReading
from ..services.hotplug import HotplugMonitor
from ..services.presets import Preset, PresetStore
from ..services.settings import ControlOptions, PerformanceOptions
from ..services.state import DisplayStateStore
from ..services.worker import DeviceWorker
from .control_rows import ContinuousRow, EnumRow, ReadOnlyRow
from .settings_dialog import SettingsDialog
from .tray_icon import make_app_icon


class MainWindow(QMainWindow):
    def __init__(
        self,
        backend: MonitorBackend,
        parent: QWidget | None = None,
        performance: PerformanceOptions | None = None,
        controls: ControlOptions | None = None,
    ) -> None:
        super().__init__(parent)
        self._controls = controls or ControlOptions()
        self._worker = DeviceWorker(backend, self, self._controls)
        self._performance = performance or PerformanceOptions()
        self._presets = PresetStore()
        self._state = DisplayStateStore()
        self._pending_apply: Preset | None = None
        self._current: Display | None = None
        self._rows: dict[int, QWidget] = {}
        self._quitting = False
        self._tray: QSystemTrayIcon | None = None
        self._signature: tuple | None = None
        self._force_reload = False
        self._detail_features: list[VcpFeature] = []
        self._detail_button: QToolButton | None = None
        self._detail_container: QWidget | None = None
        self._detail_layout: QVBoxLayout | None = None
        self._details_built = False
        self._details_loading = False
        self._cached_details: dict[int, VcpReading] | None = None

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

        settings_action = QAction("首选项…", self)
        settings_action.triggered.connect(self._open_settings)
        settings_menu = self.menuBar().addMenu("设置")
        settings_menu.addAction(settings_action)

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
        self._worker.partial_loaded.connect(self._on_partial_loaded)
        self._worker.details_loaded.connect(self._on_details_loaded)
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
        cached = self._state.load(display)
        if cached is not None:
            self._cached_details = cached.details or None
            self._render_core(display, cached.caps, cached.core, from_cache=True)
            self.statusBar().showMessage(f"已显示上次读数，正在刷新 {display.label}…")
        else:
            self._cached_details = None
            self._clear_panel()
            self._show_placeholder("正在读取核心参数…")
            self.statusBar().showMessage(f"正在读取 {display.label}…")
        self._worker.request_load(display)

    def _on_partial_loaded(
        self, display: Display, caps: Capabilities, readings: dict[int, VcpReading]
    ) -> None:
        if self._current is None or display.bus != self._current.bus:
            return
        self._render_core(display, caps, readings, from_cache=False)

    def _render_core(
        self,
        display: Display,
        caps: Capabilities,
        readings: dict[int, VcpReading],
        *,
        from_cache: bool,
    ) -> None:
        details_open = (
            self._detail_container is not None and self._detail_container.isVisible()
        )
        self._clear_panel()
        features = sorted(caps.features, key=lambda feature: catalog.sort_key(feature.code))
        self._detail_features = [
            feature for feature in features if not catalog.is_control(feature.code)
        ]

        missing = 0
        for feature in features:
            if not catalog.is_control(feature.code) or not self._controls.is_enabled(
                feature.code
            ):
                continue
            reading = readings.get(feature.code)
            if reading is None:
                missing += 1
                row = ReadOnlyRow(
                    catalog.feature_name(feature.code, feature.name), "无响应（F5 重试）"
                )
            else:
                row = self._build_row(feature, reading)
                self._rows[feature.code] = row
            row.setToolTip(f"VCP 0x{feature.code:02X} · {feature.name}")
            self._panel_layout.addWidget(row)

        if not self._rows and not self._detail_features:
            self._show_placeholder("该显示器未报告可控制的特性")
            return

        if not self._rows:
            hint = QLabel("没有可调控件")
            hint.setStyleSheet("color: palette(mid);")
            self._panel_layout.addWidget(hint)

        if self._detail_features:
            self._build_details_section()

        self._panel_layout.addStretch(1)

        if not from_cache:
            self._state.save_core(display, caps, readings)
            stored = self._state.load(display)
            self._cached_details = (
                stored.details if stored is not None and stored.details else None
            )
            parts = [display.label, f"MCCS {caps.mccs_version or '?'}"]
            if self._rows:
                parts.append(f"{len(self._rows)} 项可调")
            if missing:
                parts.append(f"{missing} 项无响应（F5 重试）")
            if self._detail_features:
                parts.append(f"{len(self._detail_features)} 项更多参数待展开")
            self.statusBar().showMessage(" · ".join(parts))

        if details_open and self._detail_button is not None:
            self._detail_button.setChecked(True)

    def _build_details_section(self) -> None:
        button = QToolButton()
        button.setText(f"更多参数与信息（{len(self._detail_features)} 项）")
        button.setCheckable(True)
        button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        button.setArrowType(Qt.RightArrow)
        button.setAutoRaise(True)
        button.toggled.connect(self._on_details_toggled)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        container.setVisible(False)

        self._detail_button = button
        self._detail_container = container
        self._detail_layout = layout
        self._details_built = False
        self._details_loading = False
        self._panel_layout.addWidget(button)
        self._panel_layout.addWidget(container)

    def _on_details_toggled(self, expanded: bool) -> None:
        if self._detail_button is None or self._detail_container is None:
            return
        self._detail_button.setArrowType(Qt.DownArrow if expanded else Qt.RightArrow)
        self._detail_container.setVisible(expanded)
        if not expanded or self._details_built or self._details_loading:
            return
        if self._cached_details is not None:
            self._build_details(self._cached_details)
            self._cached_details = None
        self._start_details_load()

    def _start_details_load(self) -> None:
        if self._current is None or self._details_loading:
            return
        self._details_loading = True
        if not self._details_built:
            self._show_details_message("正在读取更多参数…")
        self.statusBar().showMessage("正在读取更多参数…")
        self._worker.request_details(self._current)

    def _show_details_message(self, text: str) -> None:
        if self._detail_layout is None:
            return
        self._clear_layout(self._detail_layout)
        label = QLabel(text)
        label.setStyleSheet("color: palette(mid);")
        self._detail_layout.addWidget(label)

    def _build_details(self, readings: dict[int, VcpReading]) -> None:
        if self._detail_layout is None:
            return
        self._clear_layout(self._detail_layout)
        for feature in self._detail_features:
            name = catalog.feature_name(feature.code, feature.name)
            reading = readings.get(feature.code)
            if reading is None:
                row = ReadOnlyRow(name, "无响应（F5 重试）")
                self._rows.pop(feature.code, None)
            else:
                row = self._build_row(feature, reading)
                self._rows[feature.code] = row
            row.setToolTip(f"VCP 0x{feature.code:02X} · {feature.name}")
            self._detail_layout.addWidget(row)
        self._details_built = True

    def _on_details_loaded(
        self, display: Display, readings: dict[int, VcpReading]
    ) -> None:
        if self._current is None or display.bus != self._current.bus:
            return
        self._details_loading = False
        self._state.save_details(display, readings)
        if self._detail_container is not None and (
            self._details_built or self._detail_container.isVisible()
        ):
            self._build_details(readings)
        else:
            self._cached_details = readings
        self.statusBar().showMessage(f"更多参数已载入（{len(readings)} 项）", 3000)

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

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

    def _open_settings(self) -> None:
        hidden_before = set(self._controls.hidden)
        SettingsDialog(
            self, performance=self._performance, controls=self._controls
        ).exec()
        if self._controls.hidden != hidden_before:
            self._refresh_current()

    def _on_failed(self, message: str) -> None:
        self._details_loading = False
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
        settings_action = menu.addAction("首选项…")
        settings_action.triggered.connect(self._open_settings)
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
        self._detail_features = []
        self._detail_button = None
        self._detail_container = None
        self._detail_layout = None
        self._details_built = False
        self._details_loading = False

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
