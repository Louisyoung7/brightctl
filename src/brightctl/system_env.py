from __future__ import annotations

import os
import sys


def system_env(overrides: dict[str, str] | None = None) -> dict[str, str]:
    """给发行版自带命令（ddcutil、gsettings 等）准备环境变量。

    PyInstaller 启动时会把内置库目录插到 LD_LIBRARY_PATH 前面，子进程继承后
    会加载打包进来的旧版 libglib，报 undefined symbol: g_string_free_and_steal。
    这里把打包目录剔除，让子进程使用系统库。
    """
    env = dict(os.environ)
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        bundle = os.path.realpath(bundle_dir)
        entries = env.get("LD_LIBRARY_PATH", "").split(os.pathsep)
        kept = [entry for entry in entries if entry and not _within(entry, bundle)]
        if kept:
            env["LD_LIBRARY_PATH"] = os.pathsep.join(kept)
        else:
            env.pop("LD_LIBRARY_PATH", None)
    if overrides:
        env.update(overrides)
    return env


def _within(path: str, root: str) -> bool:
    real = os.path.realpath(path)
    return real == root or real.startswith(root + os.sep)
