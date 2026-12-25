from __future__ import annotations

import subprocess
from dataclasses import dataclass, field

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtNetwork import QNetworkProxy, QNetworkProxyFactory, QNetworkProxyQuery

from ..system_env import system_env

MODE_SYSTEM = "system"
MODE_NONE = "none"
MODE_MANUAL = "manual"

TYPE_HTTP = "http"
TYPE_SOCKS5 = "socks5"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 7890

PERF_COMPAT = "compat"
PERF_BALANCED = "balanced"
PERF_FAST = "fast"

PERFORMANCE_MODES: dict[str, float] = {
    PERF_COMPAT: 1.0,
    PERF_BALANCED: 0.5,
    PERF_FAST: 0.1,
}
DEFAULT_PERFORMANCE = PERF_BALANCED

# 窗口大小预设：固定三档，彻底去掉最大化/全屏
WINDOW_SIZE_COMPACT = "compact"
WINDOW_SIZE_STANDARD = "standard"
WINDOW_SIZE_LARGE = "large"
WINDOW_SIZES: dict[str, tuple[int, int]] = {
    WINDOW_SIZE_COMPACT: (720, 520),
    WINDOW_SIZE_STANDARD: (860, 620),
    WINDOW_SIZE_LARGE: (1000, 720),
}
WINDOW_SIZE_LABELS: dict[str, str] = {
    WINDOW_SIZE_COMPACT: "紧凑 · 720 × 520",
    WINDOW_SIZE_STANDARD: "标准 · 860 × 620",
    WINDOW_SIZE_LARGE: "宽敞 · 1000 × 720",
}
DEFAULT_WINDOW_SIZE = WINDOW_SIZE_COMPACT

_PROBE_URL = "https://github.com"


@dataclass
class PerformanceOptions:
    sleep_multiplier: float = PERFORMANCE_MODES[DEFAULT_PERFORMANCE]


@dataclass
class ControlOptions:
    hidden: set[int] = field(default_factory=set)

    def is_enabled(self, code: int) -> bool:
        return code not in self.hidden

    def set_enabled(self, code: int, enabled: bool) -> None:
        if enabled:
            self.hidden.discard(code)
        else:
            self.hidden.add(code)


@dataclass(frozen=True)
class ProxyConfig:
    mode: str = MODE_SYSTEM
    type: str = TYPE_HTTP
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT

    def to_proxy(self) -> QNetworkProxy:
        if self.mode == MODE_NONE:
            return _no_proxy()
        if self.mode == MODE_MANUAL:
            host = self.host.strip()
            if not host:
                return _no_proxy()
            kind = (
                QNetworkProxy.ProxyType.Socks5Proxy
                if self.type == TYPE_SOCKS5
                else QNetworkProxy.ProxyType.HttpProxy
            )
            port = self.port if 0 < self.port <= 65535 else DEFAULT_PORT
            return QNetworkProxy(kind, host, port)
        proxy = _environment_proxy()
        if proxy is None:
            proxy = _gnome_proxy()
        return proxy if proxy is not None else _no_proxy()


def _no_proxy() -> QNetworkProxy:
    return QNetworkProxy(QNetworkProxy.ProxyType.NoProxy)


def _environment_proxy() -> QNetworkProxy | None:
    proxies = QNetworkProxyFactory.systemProxyForQuery(QNetworkProxyQuery(QUrl(_PROBE_URL)))
    for proxy in proxies:
        if proxy.type() != QNetworkProxy.ProxyType.NoProxy:
            return proxy
    return None


def _gsettings(schema: str, key: str) -> str:
    try:
        result = subprocess.run(
            ["gsettings", "get", schema, key],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
            env=system_env(),
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if result.returncode != 0:
        return ""
    return result.stdout.strip().strip("'")


def _gnome_proxy() -> QNetworkProxy | None:
    # Qt 6 在 Linux 不再通过 libproxy 读取桌面代理，systemProxyForQuery() 只看环境变量，
    # 所以「跟随系统」需要额外读 GNOME 的 gsettings。
    if _gsettings("org.gnome.system.proxy", "mode") != "manual":
        return None
    for schema in ("org.gnome.system.proxy.https", "org.gnome.system.proxy.http"):
        host = _gsettings(schema, "host")
        port_text = _gsettings(schema, "port")
        if not host or not port_text.isdigit():
            continue
        port = int(port_text)
        if 0 < port <= 65535:
            return QNetworkProxy(QNetworkProxy.ProxyType.HttpProxy, host, port)
    return None


def _as_int(value: object, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_bool(value: object, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return default


def load_silent_start(settings: QSettings | None = None) -> bool:
    store = settings if settings is not None else QSettings()
    return _as_bool(store.value("startup/silent", False))


def save_silent_start(enabled: bool, settings: QSettings | None = None) -> None:
    store = settings if settings is not None else QSettings()
    store.setValue("startup/silent", enabled)


def load_proxy_config(settings: QSettings | None = None) -> ProxyConfig:
    store = settings if settings is not None else QSettings()
    return ProxyConfig(
        mode=str(store.value("proxy/mode", MODE_SYSTEM)),
        type=str(store.value("proxy/type", TYPE_HTTP)),
        host=str(store.value("proxy/host", DEFAULT_HOST)),
        port=_as_int(store.value("proxy/port", DEFAULT_PORT), DEFAULT_PORT),
    )


def save_proxy_config(config: ProxyConfig, settings: QSettings | None = None) -> None:
    store = settings if settings is not None else QSettings()
    store.setValue("proxy/mode", config.mode)
    store.setValue("proxy/type", config.type)
    store.setValue("proxy/host", config.host)
    store.setValue("proxy/port", config.port)


def load_performance_mode(settings: QSettings | None = None) -> str:
    store = settings if settings is not None else QSettings()
    mode = str(store.value("ddc/performance", DEFAULT_PERFORMANCE))
    return mode if mode in PERFORMANCE_MODES else DEFAULT_PERFORMANCE


def save_performance_mode(mode: str, settings: QSettings | None = None) -> None:
    store = settings if settings is not None else QSettings()
    store.setValue("ddc/performance", mode)


def sleep_multiplier_for(mode: str) -> float:
    return PERFORMANCE_MODES.get(mode, PERFORMANCE_MODES[DEFAULT_PERFORMANCE])


def load_control_options(settings: QSettings | None = None) -> ControlOptions:
    store = settings if settings is not None else QSettings()
    hidden: set[int] = set()
    for token in str(store.value("ddc/hidden_controls", "")).split(","):
        token = token.strip()
        if not token:
            continue
        try:
            hidden.add(int(token, 16))
        except ValueError:
            continue
    return ControlOptions(hidden=hidden)


def save_control_options(
    options: ControlOptions, settings: QSettings | None = None
) -> None:
    store = settings if settings is not None else QSettings()
    store.setValue(
        "ddc/hidden_controls", ",".join(f"{code:02X}" for code in sorted(options.hidden))
    )


def load_window_size(settings: QSettings | None = None) -> str:
    store = settings if settings is not None else QSettings()
    size = str(store.value("window/size-preset", DEFAULT_WINDOW_SIZE))
    return size if size in WINDOW_SIZES else DEFAULT_WINDOW_SIZE


def save_window_size(preset: str, settings: QSettings | None = None) -> None:
    if preset not in WINDOW_SIZES:
        return
    store = settings if settings is not None else QSettings()
    store.setValue("window/size-preset", preset)


def size_for(preset: str) -> tuple[int, int]:
    return WINDOW_SIZES.get(preset, WINDOW_SIZES[DEFAULT_WINDOW_SIZE])

