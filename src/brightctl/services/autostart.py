from __future__ import annotations

import os
import sys
from pathlib import Path

from .settings import load_silent_start

APP_NAME = "brightctl"
SILENT_FLAG = "--silent"


def autostart_dir() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME", "")
    base = Path(config_home) if config_home else Path.home() / ".config"
    return base / "autostart"


def desktop_path() -> Path:
    return autostart_dir() / f"{APP_NAME}.desktop"


def quote_exec(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("`", "\\`")
        .replace("$", "\\$")
        .replace("%", "%%")
    )
    return f'"{escaped}"'


def launch_command() -> str:
    # PyInstaller 打包后 sys.executable 就是 brightctl 二进制，不能再追加 -m。
    executable = os.path.abspath(sys.executable)
    if getattr(sys, "frozen", False):
        return quote_exec(executable)
    # 不能用 resolve()：venv 的 bin/python 通常是指向系统解释器的符号链接，
    # 解析后会丢掉虚拟环境，登录自启时 import brightctl 会失败。
    return f"{quote_exec(executable)} -m {APP_NAME}"


def desktop_entry(silent: bool = False) -> str:
    exec_line = launch_command()
    if silent:
        exec_line += f" {SILENT_FLAG}"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Brightctl\n"
        "Comment=Control external monitor settings over DDC/CI\n"
        f"Exec={exec_line}\n"
        "Icon=brightctl\n"
        "Terminal=false\n"
        "NoDisplay=true\n"
        "StartupNotify=false\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


def is_enabled(path: Path | None = None) -> bool:
    return (path or desktop_path()).is_file()


def set_enabled(
    enabled: bool, path: Path | None = None, *, silent: bool | None = None
) -> None:
    target = path or desktop_path()
    if not enabled:
        target.unlink(missing_ok=True)
        return
    if silent is None:
        silent = load_silent_start()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(desktop_entry(silent), encoding="utf-8")
    os.replace(temporary, target)
