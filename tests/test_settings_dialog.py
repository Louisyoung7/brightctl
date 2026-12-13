from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtNetwork import QNetworkProxy

import brightctl.ui.settings_dialog as settings_dialog_module
from brightctl.services import autostart
from brightctl.services.settings import (
    ControlOptions,
    PerformanceOptions,
    ProxyConfig,
    load_control_options,
    load_performance_mode,
    load_proxy_config,
)
from brightctl.ui.settings_dialog import SettingsDialog


def test_dialog_toggles_autostart_and_saves_proxy(tmp_path, monkeypatch, qapp) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)
    dialog = SettingsDialog(settings=store)

    assert not autostart.is_enabled()
    dialog._autostart.setChecked(True)
    assert autostart.is_enabled()

    dialog._mode.setCurrentIndex(dialog._mode.findData("manual"))
    dialog._type.setCurrentIndex(dialog._type.findData("socks5"))
    dialog._host.setText("10.0.0.9")
    dialog._port.setValue(1080)
    dialog.done(0)

    assert load_proxy_config(store) == ProxyConfig("manual", "socks5", "10.0.0.9", 1080)


def test_dialog_restores_saved_proxy(tmp_path, monkeypatch, qapp) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)
    dialog = SettingsDialog(settings=store)
    dialog._mode.setCurrentIndex(dialog._mode.findData("manual"))
    dialog._host.setText("proxy.lan")
    dialog._port.setValue(8118)
    dialog.done(0)

    restored = SettingsDialog(settings=store)

    assert restored._mode.currentData() == "manual"
    assert restored._host.text() == "proxy.lan"
    assert restored._port.value() == 8118


def test_proxy_controls_only_enabled_for_manual_mode(tmp_path, monkeypatch, qapp) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)
    dialog = SettingsDialog(settings=store)

    assert not dialog._host.isEnabled()
    dialog._mode.setCurrentIndex(dialog._mode.findData("manual"))
    assert dialog._host.isEnabled()
    dialog._mode.setCurrentIndex(dialog._mode.findData("none"))
    assert not dialog._host.isEnabled()


def test_performance_mode_applies_live_and_persists(
    tmp_path, monkeypatch, qapp
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)
    options = PerformanceOptions()
    dialog = SettingsDialog(settings=store, performance=options)

    assert dialog._performance.currentData() == "balanced"
    assert options.sleep_multiplier == 0.5

    dialog._performance.setCurrentIndex(dialog._performance.findData("fast"))
    assert options.sleep_multiplier == 0.1
    dialog.done(0)

    assert load_performance_mode(store) == "fast"
    restored = SettingsDialog(settings=store)
    assert restored._performance.currentData() == "fast"


def test_control_visibility_saved_and_restored(
    tmp_path, monkeypatch, qapp
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)
    options = ControlOptions()
    dialog = SettingsDialog(settings=store, controls=options)

    assert dialog._control_boxes[0x10].isChecked()
    assert dialog._control_boxes[0x62].isChecked()

    dialog._control_boxes[0x62].setChecked(False)
    dialog._control_boxes[0x12].setChecked(False)
    dialog.done(0)

    assert options.hidden == {0x12, 0x62}
    assert load_control_options(store).hidden == {0x12, 0x62}

    restored = SettingsDialog(settings=store)
    assert not restored._control_boxes[0x62].isChecked()
    assert not restored._control_boxes[0x12].isChecked()
    assert restored._control_boxes[0x10].isChecked()


def test_check_updates_applies_proxy_and_starts_request(
    tmp_path, monkeypatch, qapp
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)
    calls: list[tuple] = []

    class FakeChecker(QObject):
        update_available = Signal(str, str)
        up_to_date = Signal(str)
        check_failed = Signal(str)

        def __init__(self, version: str, parent: QObject | None = None) -> None:
            super().__init__(parent)
            calls.append(("init", version))

        def set_proxy(self, proxy) -> None:
            calls.append(("proxy", proxy.type()))

        def check(self) -> None:
            calls.append(("check",))

    monkeypatch.setattr(settings_dialog_module, "UpdateChecker", FakeChecker)
    dialog = SettingsDialog(settings=store)
    dialog._mode.setCurrentIndex(dialog._mode.findData("manual"))
    dialog._host.setText("10.0.0.8")
    dialog._port.setValue(8080)

    dialog._check_updates()

    assert ("proxy", QNetworkProxy.ProxyType.HttpProxy) in calls
    assert ("check",) in calls
    assert not dialog._check_button.isEnabled()
    assert dialog._status.text() == "正在检查更新…"
