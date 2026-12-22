from PySide6.QtCore import Qt

from brightctl.models.displays import Display
from brightctl.models.vcp import Capabilities
from brightctl.services.settings import (
    WINDOW_SIZE_COMPACT,
    WINDOW_SIZE_LARGE,
    save_window_size,
)
from brightctl.ui.main_window import MainWindow


class FakeBackend:
    def detect(self) -> list[Display]:
        return []

    def capabilities(self, display: Display) -> Capabilities:
        return Capabilities("X", "2.1", [])

    def read_vcp(self, display: Display, codes):
        return {}

    def write_vcp(self, display: Display, code: int, value: int) -> None:
        pass

    def write_vcps(self, display: Display, values: dict[int, int]) -> None:
        pass


def _make_window(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    window = MainWindow(FakeBackend())
    return window


def test_window_fixed_size_and_no_maximize(monkeypatch, tmp_path, qapp) -> None:
    window = _make_window(monkeypatch, tmp_path)
    try:
        assert window.width() == 720 and window.height() == 520
        assert window.minimumSize() == window.maximumSize()
        flags = window.windowFlags()
        assert not (flags & Qt.WindowType.WindowMaximizeButtonHint)
        assert flags & Qt.WindowType.WindowMinimizeButtonHint
    finally:
        window._quitting = True
        window.close()


def test_minimize_hides_window_to_tray(monkeypatch, tmp_path, qapp) -> None:
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QSystemTrayIcon

    window = _make_window(monkeypatch, tmp_path)
    try:
        # offscreen 下无真实系统托盘，注入占位对象走通"最小化到托盘"分支
        window._tray = QSystemTrayIcon(window)
        window.show()
        assert not window.isHidden()
        monkeypatch.setattr(window, "isMinimized", lambda: True)
        window.changeEvent(QEvent(QEvent.Type.WindowStateChange))
        assert window.isHidden()
    finally:
        window._quitting = True
        window.close()


def test_window_restores_from_saved_preset(monkeypatch, tmp_path, qapp) -> None:
    from PySide6.QtCore import QSettings

    store = QSettings()
    save_window_size(WINDOW_SIZE_LARGE, store)
    store.sync()

    window = _make_window(monkeypatch, tmp_path)
    try:
        assert window.width() == 1000 and window.height() == 720
    finally:
        window._quitting = True
        window.close()


def test_apply_window_size_changes_fixed_size(monkeypatch, tmp_path, qapp) -> None:
    window = _make_window(monkeypatch, tmp_path)
    try:
        window._apply_window_size((860, 620))
        assert window.width() == 860 and window.height() == 620
        assert window.minimumSize() == window.maximumSize()
    finally:
        window._quitting = True
        window.close()
