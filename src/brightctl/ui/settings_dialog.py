from __future__ import annotations

from PySide6.QtCore import QEvent, QSettings, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..models import catalog
from ..services import autostart
from ..services.settings import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    MODE_MANUAL,
    MODE_NONE,
    MODE_SYSTEM,
    PERF_BALANCED,
    PERF_COMPAT,
    PERF_FAST,
    TYPE_HTTP,
    TYPE_SOCKS5,
    ControlOptions,
    PerformanceOptions,
    ProxyConfig,
    load_control_options,
    load_performance_mode,
    load_proxy_config,
    load_silent_start,
    load_window_size,
    save_control_options,
    save_performance_mode,
    save_proxy_config,
    save_silent_start,
    save_window_size,
    sleep_multiplier_for,
    size_for,
    WINDOW_SIZE_LABELS,
)
from ..services.updates import Release, UpdateChecker, UpdateInstaller, release_tag
from .icons import themed_icon
from .widgets import CardSection, ComboBox, SpinStepper


class SettingsDialog(QDialog):
    windowSizeChanged = Signal(tuple)

    def __init__(
        self,
        parent: QWidget | None = None,
        settings: QSettings | None = None,
        performance: PerformanceOptions | None = None,
        controls: ControlOptions | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings if settings is not None else QSettings()
        self._options = performance
        self._controls = (
            controls if controls is not None else load_control_options(self._settings)
        )
        self._checker: UpdateChecker | None = None
        self._installer: UpdateInstaller | None = None
        self._progress: QProgressDialog | None = None
        self._release: Release | None = None
        self._release_url = ""
        self._installing = False

        self.setWindowTitle("Brightctl 设置")
        self.resize(680, 500)
        self.setMinimumSize(620, 460)

        self._nav = QListWidget()
        self._nav.setObjectName("nav")
        self._nav.setFixedWidth(150)
        self._nav.setIconSize(QSize(16, 16))
        self._nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._stack = QStackedWidget()

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._nav)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        right_layout.addWidget(self._stack, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(20, 8, 20, 14)
        footer.addStretch(1)
        close_button = QPushButton("关闭")
        close_button.setProperty("variant", "primary")
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        right_layout.addLayout(footer)
        outer.addWidget(right, 1)

        self._build_general_page(self._add_page("settings", "通用"))
        self._build_controls_page(self._add_page("sliders", "参数"))
        self._build_network_page(self._add_page("globe", "网络"))
        self._build_update_page(self._add_page("download", "更新"))
        self._nav.currentRowChanged.connect(self._stack.setCurrentIndex)
        self._nav.setCurrentRow(0)

    def _add_page(self, icon_name: str, title: str) -> QVBoxLayout:
        item = QListWidgetItem(themed_icon(icon_name, "secondary", 16), title)
        item.setSizeHint(QSize(0, 40))
        self._nav.addItem(item)

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._stack.addWidget(page)
        return layout

    def _build_general_page(self, layout: QVBoxLayout) -> None:
        start = CardSection("启动")
        self._autostart = QCheckBox("登录时自动启动 Brightctl")
        self._autostart.setChecked(autostart.is_enabled())
        self._autostart.toggled.connect(self._on_autostart_toggled)
        start.add_row(self._autostart)

        self._silent_start = QCheckBox("静默启动（登录自启时不显示窗口）")
        self._silent_start.setChecked(load_silent_start(self._settings))
        self._silent_start.toggled.connect(self._on_silent_start_toggled)
        start.add_row(self._silent_start)
        silent_hint = QLabel(
            "开启后开机自启仅驻留系统托盘，点击托盘图标可唤出窗口；"
            "手动启动应用仍会显示窗口。若系统托盘不可用，会自动退回显示窗口。"
        )
        silent_hint.setWordWrap(True)
        silent_hint.setProperty("role", "secondary")
        start.add_row(silent_hint)
        layout.addWidget(start)

        window = CardSection("窗口大小")
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        self._window_size = ComboBox()
        for preset, label in WINDOW_SIZE_LABELS.items():
            self._window_size.addItem(label, preset)
        current = load_window_size(self._settings)
        index = self._window_size.findData(current)
        self._window_size.setCurrentIndex(index if index >= 0 else 0)
        form.addRow("预设尺寸", self._window_size)
        window.add_layout(form)
        window_hint = QLabel(
            "窗口固定为所选尺寸，不支持最大化或全屏。切换后立即生效。"
        )
        window_hint.setWordWrap(True)
        window_hint.setProperty("role", "secondary")
        window.add_row(window_hint)
        layout.addWidget(window)
        self._window_size.currentIndexChanged.connect(self._on_window_size_changed)

        performance = CardSection("读取性能")
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        self._performance = ComboBox()
        self._performance.addItem("兼容（最稳，较慢）", PERF_COMPAT)
        self._performance.addItem("平衡（推荐）", PERF_BALANCED)
        self._performance.addItem("快速（最快，个别显示器可能出错）", PERF_FAST)
        form.addRow("DDC 速度", self._performance)
        performance.add_layout(form)
        performance_hint = QLabel(
            "调低 DDC 通信间隔可加快读取和写入。快速模式最省时，若出现读数异常请改回平衡。"
        )
        performance_hint.setWordWrap(True)
        performance_hint.setProperty("role", "secondary")
        performance.add_row(performance_hint)
        layout.addWidget(performance)
        layout.addStretch(1)

        mode = load_performance_mode(self._settings)
        index = self._performance.findData(mode)
        self._performance.setCurrentIndex(
            index if index >= 0 else self._performance.findData(PERF_BALANCED)
        )
        self._performance.currentIndexChanged.connect(self._on_performance_changed)

    def _build_controls_page(self, layout: QVBoxLayout) -> None:
        card = CardSection("显示的参数")
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(8)
        select_all = QPushButton("全选")
        select_all.setProperty("variant", "ghost")
        select_all.setProperty("accent", True)
        select_all.clicked.connect(lambda: self._set_all_controls(True))
        select_none = QPushButton("全不选")
        select_none.setProperty("variant", "ghost")
        select_none.setProperty("accent", True)
        select_none.clicked.connect(lambda: self._set_all_controls(False))
        actions.addWidget(select_all)
        actions.addWidget(select_none)
        actions.addStretch(1)
        card.add_layout(actions)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        self._control_boxes: dict[int, QCheckBox] = {}
        choices = catalog.control_choices()
        for index, (code, info) in enumerate(choices):
            box = QCheckBox(info.name)
            box.setChecked(self._controls.is_enabled(code))
            box.toggled.connect(
                lambda checked, code=code: self._on_control_toggled(code, checked)
            )
            self._control_boxes[code] = box
            grid.addWidget(box, index // 2, index % 2)
        card.add_layout(grid)
        controls_hint = QLabel(
            "未勾选的参数不会显示，也不会通过 DDC 读取，可减少启动和刷新耗时。"
        )
        controls_hint.setWordWrap(True)
        controls_hint.setProperty("role", "secondary")
        card.add_row(controls_hint)
        layout.addWidget(card)
        layout.addStretch(1)

    def _build_network_page(self, layout: QVBoxLayout) -> None:
        card = CardSection("代理")
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)

        self._mode = ComboBox()
        self._mode.addItem("跟随系统 / 环境变量", MODE_SYSTEM)
        self._mode.addItem("不使用代理", MODE_NONE)
        self._mode.addItem("手动配置", MODE_MANUAL)
        form.addRow("代理", self._mode)

        self._type = ComboBox()
        self._type.addItem("HTTP", TYPE_HTTP)
        self._type.addItem("SOCKS5", TYPE_SOCKS5)
        form.addRow("类型", self._type)

        self._host = QLineEdit()
        self._host.setPlaceholderText(DEFAULT_HOST)
        form.addRow("地址", self._host)

        self._port = SpinStepper()
        self._port.setRange(1, 65535)
        self._port.setValue(DEFAULT_PORT)
        self._port.setFixedWidth(120)
        form.addRow("端口", self._port)
        card.add_layout(form)

        proxy_hint = QLabel("代理仅用于检查更新。GitHub 访问受限时请在此配置。")
        proxy_hint.setWordWrap(True)
        proxy_hint.setProperty("role", "secondary")
        card.add_row(proxy_hint)
        layout.addWidget(card)
        layout.addStretch(1)

        self._mode.currentIndexChanged.connect(self._update_proxy_controls)
        self._load_proxy()
        self._update_proxy_controls()

    def _build_update_page(self, layout: QVBoxLayout) -> None:
        card = CardSection("版本与更新")
        version_label = QLabel(f"当前版本：{__version__}")
        version_label.setProperty("role", "secondary")
        card.add_row(version_label)

        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(8)
        self._check_button = QPushButton("检查更新")
        self._check_button.setProperty("variant", "primary")
        self._check_button.clicked.connect(self._check_updates)
        self._install_button = QPushButton("下载并安装")
        self._install_button.setProperty("variant", "primary")
        self._install_button.setVisible(False)
        self._install_button.clicked.connect(self._start_install)
        self._open_button = QPushButton("打开发布页")
        self._open_button.setProperty("variant", "ghost")
        self._open_button.setVisible(False)
        self._open_button.clicked.connect(self._open_release_page)
        buttons.addWidget(self._check_button)
        buttons.addWidget(self._install_button)
        buttons.addWidget(self._open_button)
        buttons.addStretch(1)
        card.add_layout(buttons)

        self._status = QLabel("点击「检查更新」获取 GitHub 上的最新版本。")
        self._status.setWordWrap(True)
        self._status.setProperty("role", "secondary")
        card.add_row(self._status)
        layout.addWidget(card)
        layout.addStretch(1)

    def _on_window_size_changed(self) -> None:
        preset = str(self._window_size.currentData())
        save_window_size(preset, self._settings)
        self.windowSizeChanged.emit(size_for(preset))

    def _set_all_controls(self, checked: bool) -> None:
        for box in self._control_boxes.values():
            box.setChecked(checked)

    def done(self, result: int) -> None:  # noqa: N802 - Qt override
        self._save_proxy()
        super().done(result)

    def _proxy_config(self) -> ProxyConfig:
        return ProxyConfig(
            mode=str(self._mode.currentData()),
            type=str(self._type.currentData()),
            host=self._host.text().strip(),
            port=self._port.value(),
        )

    def _load_proxy(self) -> None:
        config = load_proxy_config(self._settings)
        index = self._mode.findData(config.mode)
        self._mode.setCurrentIndex(index if index >= 0 else 0)
        index = self._type.findData(config.type)
        self._type.setCurrentIndex(index if index >= 0 else 0)
        self._host.setText(config.host)
        self._port.setValue(config.port)

    def _save_proxy(self) -> None:
        save_proxy_config(self._proxy_config(), self._settings)

    def _update_proxy_controls(self) -> None:
        manual = self._mode.currentData() == MODE_MANUAL
        for widget in (self._type, self._host, self._port):
            widget.setEnabled(manual)

    def _on_performance_changed(self) -> None:
        mode = str(self._performance.currentData())
        save_performance_mode(mode, self._settings)
        if self._options is not None:
            self._options.sleep_multiplier = sleep_multiplier_for(mode)

    def _on_control_toggled(self, code: int, checked: bool) -> None:
        self._controls.set_enabled(code, checked)
        save_control_options(self._controls, self._settings)

    def _on_autostart_toggled(self, enabled: bool) -> None:
        try:
            autostart.set_enabled(enabled, silent=self._silent_start.isChecked())
        except OSError as exc:
            self._autostart.blockSignals(True)
            self._autostart.setChecked(not enabled)
            self._autostart.blockSignals(False)
            QMessageBox.warning(self, "开机自启", f"写入自启项失败：{exc}")

    def _on_silent_start_toggled(self, enabled: bool) -> None:
        save_silent_start(enabled, self._settings)
        if not autostart.is_enabled():
            return
        try:
            autostart.set_enabled(True, silent=enabled)
        except OSError as exc:
            save_silent_start(not enabled, self._settings)
            self._silent_start.blockSignals(True)
            self._silent_start.setChecked(not enabled)
            self._silent_start.blockSignals(False)
            QMessageBox.warning(self, "静默启动", f"更新自启项失败：{exc}")

    def _check_updates(self) -> None:
        self._save_proxy()
        if self._checker is None:
            self._checker = UpdateChecker(__version__, self)
            self._checker.update_available.connect(self._on_update_available)
            self._checker.up_to_date.connect(self._on_up_to_date)
            self._checker.check_failed.connect(self._on_check_failed)
        self._checker.set_proxy(self._proxy_config().to_proxy())

        self._release = None
        self._check_button.setEnabled(False)
        self._install_button.setVisible(False)
        self._install_button.setEnabled(True)
        self._open_button.setVisible(False)
        self._status.setText("正在检查更新…")
        self._checker.check()

    def _on_update_available(self, version: str, url: str) -> None:
        self._check_button.setEnabled(True)
        self._release = Release(version=version, title=version, url=url)
        self._release_url = url
        self._status.setText(f"发现新版本 {version}（当前 {__version__}）。")
        self._install_button.setVisible(bool(url and release_tag(url)))
        self._open_button.setVisible(bool(url))

    def _on_up_to_date(self, version: str) -> None:
        self._check_button.setEnabled(True)
        self._install_button.setVisible(False)
        self._open_button.setVisible(False)
        self._status.setText(f"已是最新版本（{version}）。")

    def _on_check_failed(self, message: str) -> None:
        self._check_button.setEnabled(True)
        self._install_button.setVisible(False)
        self._open_button.setVisible(False)
        self._status.setText(message)

    def _start_install(self) -> None:
        release = self._release
        if release is None:
            return
        if self._installer is None:
            self._installer = UpdateInstaller(self)
            self._installer.download_progress.connect(self._on_download_progress)
            self._installer.installing.connect(self._on_installing)
            self._installer.finished.connect(self._on_install_finished)
            self._installer.failed.connect(self._on_install_failed)
        self._installer.set_proxy(self._proxy_config().to_proxy())

        self._installing = False
        self._check_button.setEnabled(False)
        self._install_button.setEnabled(False)
        self._status.setText("正在下载更新包…")
        self._show_progress("正在下载更新包…")
        self._installer.install(release)

    def _show_progress(self, label: str) -> None:
        if self._progress is None:
            self._progress = QProgressDialog(label, "取消", 0, 0, self)
            self._progress.setWindowTitle("正在更新 Brightctl")
            self._progress.setWindowModality(Qt.WindowModality.WindowModal)
            self._progress.setAutoClose(False)
            self._progress.setAutoReset(False)
            self._progress.setMinimumDuration(0)
            self._progress.canceled.connect(self._cancel_download)
            self._progress.installEventFilter(self)
        else:
            self._progress.setLabelText(label)
        self._progress.show()

    def _close_progress(self) -> None:
        progress, self._progress = self._progress, None
        if progress is None:
            return
        progress.removeEventFilter(self)
        progress.hide()
        progress.deleteLater()
        self._installing = False

    def _on_download_progress(self, received: int, total: int) -> None:
        if self._progress is None:
            return
        if total > 0:
            percent = received * 100 // total
            self._progress.setRange(0, 100)
            self._progress.setValue(percent)
            self._progress.setLabelText(f"正在下载更新包… {percent}%")
        else:
            self._progress.setRange(0, 0)
            self._progress.setLabelText("正在下载更新包…")

    def _on_installing(self) -> None:
        self._installing = True
        self._status.setText("正在安装，请在授权窗口输入密码…")
        if self._progress is not None:
            self._progress.setRange(0, 0)
            self._progress.setLabelText("正在安装，请在授权窗口输入密码…")
            self._progress.setCancelButton(None)

    def _on_install_finished(self, success: bool, message: str) -> None:
        self._close_progress()
        self._check_button.setEnabled(True)
        self._install_button.setEnabled(True)
        if success:
            self._release = None
            self._install_button.setVisible(False)
            self._open_button.setVisible(False)
            self._status.setText(message)
            QMessageBox.information(self, "更新完成", message)
        else:
            self._status.setText(message.splitlines()[0])
            QMessageBox.warning(self, "安装失败", message)

    def _on_install_failed(self, message: str) -> None:
        self._close_progress()
        self._check_button.setEnabled(True)
        self._install_button.setEnabled(True)
        self._status.setText(message.splitlines()[0])
        QMessageBox.warning(self, "更新失败", message)

    def _cancel_download(self) -> None:
        if self._installing:
            return
        if self._installer is not None:
            self._installer.cancel()
        self._close_progress()
        self._check_button.setEnabled(True)
        self._install_button.setEnabled(True)
        self._status.setText("已取消更新。")

    def eventFilter(self, watched: object, event: QEvent) -> bool:  # noqa: N802
        # 安装阶段没有取消按钮，ESC 不应关掉进度窗口让人误以为已取消
        if (
            watched is self._progress
            and self._installing
            and event.type() == QEvent.Type.KeyPress
            and event.key() == Qt.Key.Key_Escape
        ):
            return True
        return super().eventFilter(watched, event)

    def _open_release_page(self) -> None:
        if self._release_url:
            QDesktopServices.openUrl(QUrl(self._release_url))
