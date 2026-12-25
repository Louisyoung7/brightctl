from brightctl.services import autostart


def test_disabled_when_no_file(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    assert autostart.desktop_path() == tmp_path / "autostart" / "brightctl.desktop"
    assert not autostart.is_enabled()
    autostart.set_enabled(False)
    assert not autostart.is_enabled()


def test_enable_writes_quoted_exec(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(autostart.sys, "executable", "/opt/my venv/bin/python")

    autostart.set_enabled(True)

    path = autostart.desktop_path()
    text = path.read_text(encoding="utf-8")
    assert text.startswith("[Desktop Entry]\n")
    assert 'Exec="/opt/my venv/bin/python" -m brightctl' in text
    assert "X-GNOME-Autostart-enabled=true" in text
    assert "Terminal=false" in text
    assert autostart.is_enabled()
    assert not path.with_name(path.name + ".tmp").exists()


def test_disable_removes_entry(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    autostart.set_enabled(True)
    autostart.set_enabled(False)

    assert not autostart.desktop_path().exists()
    assert not autostart.is_enabled()


def test_desktop_entry_uses_injected_path(tmp_path) -> None:
    path = tmp_path / "custom" / "brightctl.desktop"

    assert not autostart.is_enabled(path)
    autostart.set_enabled(True, path)
    assert autostart.is_enabled(path)
    autostart.set_enabled(False, path)
    assert not path.exists()


def test_frozen_build_uses_binary_without_module_flag(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(autostart.sys, "executable", "/opt/brightctl/brightctl")
    monkeypatch.setattr(autostart.sys, "frozen", True, raising=False)

    autostart.set_enabled(True)

    text = autostart.desktop_path().read_text(encoding="utf-8")
    assert 'Exec="/opt/brightctl/brightctl"\n' in text
    assert "-m brightctl" not in text


def test_quote_exec_escapes_special_characters() -> None:
    assert autostart.quote_exec("/tmp/a b") == '"/tmp/a b"'
    assert autostart.quote_exec('/tmp/a"b') == '"/tmp/a\\"b"'
    assert autostart.quote_exec("/tmp/a\\b") == '"/tmp/a\\\\b"'
    assert autostart.quote_exec("/tmp/100%") == '"/tmp/100%%"'
    assert autostart.quote_exec("/tmp/$x`y`") == '"/tmp/\\$x\\`y\\`"'


def test_desktop_entry_silent_flag(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(autostart.sys, "executable", "/opt/brightctl/brightctl")
    monkeypatch.setattr(autostart.sys, "frozen", True, raising=False)

    assert "--silent" not in autostart.desktop_entry()
    assert 'Exec="/opt/brightctl/brightctl" --silent' in autostart.desktop_entry(True)

    autostart.set_enabled(True, silent=True)
    assert "--silent" in autostart.desktop_path().read_text(encoding="utf-8")
    autostart.set_enabled(True, silent=False)
    assert "--silent" not in autostart.desktop_path().read_text(encoding="utf-8")


def test_set_enabled_defaults_to_saved_silent_preference(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(autostart, "load_silent_start", lambda: True)

    autostart.set_enabled(True)

    assert "--silent" in autostart.desktop_path().read_text(encoding="utf-8")
