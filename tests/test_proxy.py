from PySide6.QtCore import QSettings
from PySide6.QtNetwork import QNetworkProxy

from brightctl.services import settings as proxy_settings
from brightctl.services.settings import ProxyConfig, load_proxy_config, save_proxy_config


def test_manual_http_proxy() -> None:
    proxy = ProxyConfig("manual", "http", "127.0.0.1", 7890).to_proxy()

    assert proxy.type() == QNetworkProxy.ProxyType.HttpProxy
    assert proxy.hostName() == "127.0.0.1"
    assert proxy.port() == 7890


def test_manual_socks5_proxy() -> None:
    proxy = ProxyConfig("manual", "socks5", "10.0.0.2", 1080).to_proxy()

    assert proxy.type() == QNetworkProxy.ProxyType.Socks5Proxy
    assert proxy.hostName() == "10.0.0.2"
    assert proxy.port() == 1080


def test_manual_proxy_requires_host() -> None:
    proxy = ProxyConfig("manual", "http", "   ", 7890).to_proxy()

    assert proxy.type() == QNetworkProxy.ProxyType.NoProxy


def test_none_mode_returns_no_proxy() -> None:
    assert ProxyConfig("none").to_proxy().type() == QNetworkProxy.ProxyType.NoProxy


def test_system_mode_prefers_environment(monkeypatch) -> None:
    env_proxy = QNetworkProxy(QNetworkProxy.ProxyType.HttpProxy, "10.0.0.3", 8080)
    gnome_proxy = QNetworkProxy(QNetworkProxy.ProxyType.HttpProxy, "10.0.0.4", 8081)
    monkeypatch.setattr(proxy_settings, "_environment_proxy", lambda: env_proxy)
    monkeypatch.setattr(proxy_settings, "_gnome_proxy", lambda: gnome_proxy)

    proxy = ProxyConfig("system").to_proxy()

    assert proxy.hostName() == "10.0.0.3"


def test_system_mode_falls_back_to_gnome(monkeypatch) -> None:
    gnome_proxy = QNetworkProxy(QNetworkProxy.ProxyType.HttpProxy, "10.0.0.4", 8081)
    monkeypatch.setattr(proxy_settings, "_environment_proxy", lambda: None)
    monkeypatch.setattr(proxy_settings, "_gnome_proxy", lambda: gnome_proxy)

    proxy = ProxyConfig("system").to_proxy()

    assert proxy.hostName() == "10.0.0.4"
    assert proxy.port() == 8081


def test_system_mode_without_proxy(monkeypatch) -> None:
    monkeypatch.setattr(proxy_settings, "_environment_proxy", lambda: None)
    monkeypatch.setattr(proxy_settings, "_gnome_proxy", lambda: None)

    assert ProxyConfig("system").to_proxy().type() == QNetworkProxy.ProxyType.NoProxy


def test_gnome_proxy_reads_https_then_http(monkeypatch) -> None:
    values = {
        ("org.gnome.system.proxy", "mode"): "manual",
        ("org.gnome.system.proxy.https", "host"): "192.168.1.10",
        ("org.gnome.system.proxy.https", "port"): "3128",
    }
    monkeypatch.setattr(
        proxy_settings, "_gsettings", lambda schema, key: values.get((schema, key), "")
    )

    proxy = proxy_settings._gnome_proxy()

    assert proxy is not None
    assert proxy.hostName() == "192.168.1.10"
    assert proxy.port() == 3128


def test_gnome_proxy_ignores_non_manual_mode(monkeypatch) -> None:
    def fake(schema: str, key: str) -> str:
        return "none" if key == "mode" else "10.0.0.5"

    monkeypatch.setattr(proxy_settings, "_gsettings", fake)

    assert proxy_settings._gnome_proxy() is None


def test_proxy_config_roundtrip(tmp_path) -> None:
    store = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    config = ProxyConfig("manual", "socks5", "proxy.local", 1080)

    save_proxy_config(config, store)

    assert load_proxy_config(store) == config


def test_proxy_config_defaults(tmp_path) -> None:
    store = QSettings(str(tmp_path / "empty.ini"), QSettings.Format.IniFormat)

    assert load_proxy_config(store) == ProxyConfig()
