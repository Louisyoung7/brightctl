import signal as signal_module
from types import SimpleNamespace

import brightctl.app as app_module


class FakeApp:
    def __init__(self, argv):
        self.argv = argv

    def setApplicationName(self, *_args):
        pass

    def setApplicationDisplayName(self, *_args):
        pass

    def setOrganizationName(self, *_args):
        pass

    def setWindowIcon(self, *_args):
        pass

    def quit(self):
        pass

    def exec(self):
        return 0


class FakeTimer:
    timeout = SimpleNamespace(connect=lambda *_args: None)

    def setInterval(self, _interval):
        pass

    def start(self):
        pass


class FakeWindow:
    tray_available = True

    def __init__(self, _backend, performance=None, controls=None):
        self.shown = False

    def show(self):
        self.shown = True


def _patch_gui(monkeypatch, tray_available=True):
    windows = []

    class Window(FakeWindow):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.tray_available = tray_available
            windows.append(self)

    fake_app = FakeApp([])

    def make_app(argv):
        fake_app.argv = argv
        return fake_app

    monkeypatch.setattr("PySide6.QtWidgets.QApplication", make_app)
    monkeypatch.setattr("PySide6.QtCore.QTimer", FakeTimer)
    monkeypatch.setattr("brightctl.backends.ddcutil_cli.DdcutilCLI", lambda **_: None)
    monkeypatch.setattr("brightctl.ui.main_window.MainWindow", Window)
    monkeypatch.setattr("brightctl.ui.theme.apply_theme", lambda _app: None)
    monkeypatch.setattr("brightctl.ui.tray_icon.make_app_icon", lambda: None)
    monkeypatch.setattr(signal_module, "signal", lambda *_args: None)
    return fake_app, windows


def test_gui_shows_window_without_silent(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr("sys.argv", ["brightctl"])
    fake_app, windows = _patch_gui(monkeypatch)

    assert app_module.main() == 0
    assert fake_app.argv == ["brightctl"]
    assert len(windows) == 1
    assert windows[0].shown


def test_silent_flag_hides_window_with_tray(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr("sys.argv", ["brightctl", "--silent"])
    fake_app, windows = _patch_gui(monkeypatch, tray_available=True)

    assert app_module.main() == 0
    assert fake_app.argv == ["brightctl"]
    assert len(windows) == 1
    assert not windows[0].shown


def test_silent_flag_falls_back_to_window_without_tray(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr("sys.argv", ["brightctl", "--silent"])
    _fake_app, windows = _patch_gui(monkeypatch, tray_available=False)

    assert app_module.main() == 0
    assert len(windows) == 1
    assert windows[0].shown


def test_silent_flag_does_not_interfere_with_cli(tmp_path, monkeypatch) -> None:
    seen = []
    monkeypatch.setattr(app_module.cli, "run", lambda argv: seen.append(argv) or 0)
    monkeypatch.setattr("sys.argv", ["brightctl", "--silent", "detect"])
    _patch_gui(monkeypatch)

    assert app_module.main() == 0
    assert seen == [["detect"]]
