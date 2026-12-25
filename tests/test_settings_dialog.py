from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtNetwork import QNetworkProxy

import brightctl.ui.settings_dialog as settings_dialog_module
from brightctl.services import autostart
from brightctl.services.settings import (
    ControlOptions,
    PerformanceOptions,
    ProxyConfig,
    WINDOW_SIZE_COMPACT,
    WINDOW_SIZE_LARGE,
    WINDOW_SIZE_STANDARD,
    load_control_options,
    load_performance_mode,
    load_proxy_config,
    load_silent_start,
    load_window_size,
    save_silent_start,
    save_window_size,
    size_for,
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


def test_window_size_preset_load_save_and_fallback(tmp_path) -> None:
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)

    assert load_window_size(store) == WINDOW_SIZE_COMPACT

    save_window_size(WINDOW_SIZE_LARGE, store)
    assert load_window_size(store) == WINDOW_SIZE_LARGE

    # 未知值回退到默认档
    store.setValue("window/size-preset", "bogus")
    assert load_window_size(store) == WINDOW_SIZE_COMPACT

    assert size_for(WINDOW_SIZE_COMPACT) == (720, 520)
    assert size_for(WINDOW_SIZE_STANDARD) == (860, 620)
    assert size_for(WINDOW_SIZE_LARGE) == (1000, 720)


def test_dialog_emits_window_size_change_and_persists(tmp_path, qapp) -> None:
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)
    dialog = SettingsDialog(settings=store)
    seen: list[tuple[int, int]] = []
    dialog.windowSizeChanged.connect(seen.append)

    assert dialog._window_size.currentData() == WINDOW_SIZE_COMPACT

    index = dialog._window_size.findData(WINDOW_SIZE_STANDARD)
    dialog._window_size.setCurrentIndex(index)

    assert seen == [(860, 620)]
    assert load_window_size(store) == WINDOW_SIZE_STANDARD

    restored = SettingsDialog(settings=store)
    assert restored._window_size.currentData() == WINDOW_SIZE_STANDARD


def test_silent_start_persists_and_updates_autostart(tmp_path, monkeypatch, qapp) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)

    assert not load_silent_start(store)
    dialog = SettingsDialog(settings=store)
    assert not dialog._silent_start.isChecked()

    dialog._autostart.setChecked(True)
    dialog._silent_start.setChecked(True)
    assert "--silent" in autostart.desktop_path().read_text(encoding="utf-8")

    dialog._silent_start.setChecked(False)
    assert "--silent" not in autostart.desktop_path().read_text(encoding="utf-8")

    dialog.done(0)
    assert not load_silent_start(store)
    assert not SettingsDialog(settings=store)._silent_start.isChecked()


def test_silent_start_applied_when_autostart_enabled_later(
    tmp_path, monkeypatch, qapp
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)
    dialog = SettingsDialog(settings=store)
    dialog._silent_start.setChecked(True)
    dialog.done(0)

    assert not autostart.is_enabled()
    assert load_silent_start(store)

    restored = SettingsDialog(settings=store)
    assert restored._silent_start.isChecked()
    restored._autostart.setChecked(True)
    assert "--silent" in autostart.desktop_path().read_text(encoding="utf-8")


def test_silent_start_reads_string_bool_values(tmp_path) -> None:
    store = QSettings(str(tmp_path / "dialog.ini"), QSettings.Format.IniFormat)
    store.setValue("startup/silent", "true")
    assert load_silent_start(store)
    store.setValue("startup/silent", "false")
    assert not load_silent_start(store)
