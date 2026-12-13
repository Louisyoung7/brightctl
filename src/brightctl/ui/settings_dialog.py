from __future__ import annotations

from PySide6.QtCore import QEvent, QSettings, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QSpinBox,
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
    save_control_options,
    save_performance_mode,
    save_proxy_config,
    sleep_multiplier_for,
)
from ..services.updates import Release, UpdateChecker, UpdateInstaller, release_tag


class SettingsDialog(QDialog):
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
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(12)

        general = QGroupBox("通用")
        general_layout = QVBoxLayout(general)
        self._autostart = QCheckBox("登录时自动启动 Brightctl")
        self._autostart.setChecked(autostart.is_enabled())
        self._autostart.toggled.connect(self._on_autostart_toggled)
        general_layout.addWidget(self._autostart)
        layout.addWidget(general)

        performance_group = QGroupBox("读取性能")
        performance_form = QFormLayout(performance_group)
        performance_form.setHorizontalSpacing(12)
        performance_form.setVerticalSpacing(8)
        self._performance = QComboBox(performance_group)
        self._performance.addItem("兼容（最稳，较慢）", PERF_COMPAT)
        self._performance.addItem("平衡（推荐）", PERF_BALANCED)
        self._performance.addItem("快速（最快，个别显示器可能出错）", PERF_FAST)
        performance_form.addRow("DDC 速度", self._performance)
        performance_hint = QLabel(
            "调低 DDC 通信间隔可加快读取和写入。快速模式最省时，若出现读数异常请改回平衡。",
            performance_group,
        )
        performance_hint.setWordWrap(True)
        performance_hint.setStyleSheet("color: palette(mid);")
        performance_form.addRow(performance_hint)
        layout.addWidget(performance_group)

        controls_group = QGroupBox("显示的参数")
        controls_layout = QGridLayout(controls_group)
        controls_layout.setHorizontalSpacing(16)
        controls_layout.setVerticalSpacing(8)
        self._control_boxes: dict[int, QCheckBox] = {}
        choices = catalog.control_choices()
        for index, (code, info) in enumerate(choices):
            box = QCheckBox(info.name, controls_group)
            box.setChecked(self._controls.is_enabled(code))
            box.toggled.connect(
                lambda checked, code=code: self._on_control_toggled(code, checked)
            )
            self._control_boxes[code] = box
            controls_layout.addWidget(box, index // 2, index % 2)
        controls_hint = QLabel(
            "未勾选的参数不会显示，也不会通过 DDC 读取，可减少启动和刷新耗时。",
            controls_group,
        )
        controls_hint.setWordWrap(True)
        controls_hint.setStyleSheet("color: palette(mid);")
        controls_layout.addWidget(controls_hint, (len(choices) + 1) // 2, 0, 1, 2)
        layout.addWidget(controls_group)

        network = QGroupBox("网络")
        form = QFormLayout(network)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self._mode = QComboBox(network)
        self._mode.addItem("跟随系统 / 环境变量", MODE_SYSTEM)
        self._mode.addItem("不使用代理", MODE_NONE)
        self._mode.addItem("手动配置", MODE_MANUAL)
        form.addRow("代理", self._mode)

        self._type = QComboBox(network)
        self._type.addItem("HTTP", TYPE_HTTP)
        self._type.addItem("SOCKS5", TYPE_SOCKS5)
        form.addRow("类型", self._type)

        self._host = QLineEdit(network)
        self._host.setPlaceholderText(DEFAULT_HOST)
        form.addRow("地址", self._host)

        self._port = QSpinBox(network)
        self._port.setRange(1, 65535)
        self._port.setValue(DEFAULT_PORT)
        form.addRow("端口", self._port)

        proxy_hint = QLabel("代理仅用于检查更新。GitHub 访问受限时请在此配置。", network)
        proxy_hint.setWordWrap(True)
        proxy_hint.setStyleSheet("color: palette(mid);")
        form.addRow(proxy_hint)
        layout.addWidget(network)

        update = QGroupBox("更新")
        update_layout = QVBoxLayout(update)
        version_label = QLabel(f"当前版本：{__version__}", update)
        version_label.setStyleSheet("color: palette(mid);")
        update_layout.addWidget(version_label)

        buttons = QHBoxLayout()
        self._check_button = QPushButton("检查更新", update)
        self._check_button.clicked.connect(self._check_updates)
        self._install_button = QPushButton("下载并安装", update)
        self._install_button.setVisible(False)
        self._install_button.clicked.connect(self._start_install)
        self._open_button = QPushButton("打开发布页", update)
        self._open_button.setVisible(False)
        self._open_button.clicked.connect(self._open_release_page)
        buttons.addWidget(self._check_button)
        buttons.addWidget(self._install_button)
        buttons.addWidget(self._open_button)
        buttons.addStretch(1)
        update_layout.addLayout(buttons)

        self._status = QLabel("点击「检查更新」获取 GitHub 上的最新版本。", update)
        self._status.setWordWrap(True)
        self._status.setStyleSheet("color: palette(mid);")
        update_layout.addWidget(self._status)
        layout.addWidget(update)

        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close_button = QPushButton("关闭", self)
        close_button.clicked.connect(self.accept)
        close_row.addWidget(close_button)
        layout.addLayout(close_row)

        self._mode.currentIndexChanged.connect(self._update_proxy_controls)
        self._load_proxy()
        self._update_proxy_controls()

        mode = load_performance_mode(self._settings)
        index = self._performance.findData(mode)
        self._performance.setCurrentIndex(
            index if index >= 0 else self._performance.findData(PERF_BALANCED)
        )
        self._performance.currentIndexChanged.connect(self._on_performance_changed)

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
            autostart.set_enabled(enabled)
        except OSError as exc:
            self._autostart.blockSignals(True)
            self._autostart.setChecked(not enabled)
            self._autostart.blockSignals(False)
            QMessageBox.warning(self, "开机自启", f"写入自启项失败：{exc}")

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
