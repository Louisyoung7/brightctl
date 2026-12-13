from __future__ import annotations

import subprocess
from typing import Sequence

from ..models.displays import Display
from ..models.vcp import Capabilities, VcpReading
from ..system_env import system_env
from .ddcutil_output import parse_capabilities, parse_detect_brief, parse_terse_vcp


class DdcutilError(RuntimeError):
    pass


class DdcutilCLI:
    def __init__(self, executable: str = "ddcutil") -> None:
        self._executable = executable

    def detect(self) -> list[Display]:
        return parse_detect_brief(self._run(["detect", "--brief"], timeout=30))

    def capabilities(self, display: Display) -> Capabilities:
        text = self._run(["--bus", str(display.bus), "capabilities"], timeout=30)
        return parse_capabilities(text)

    def read_vcp(self, display: Display, codes: Sequence[int]) -> dict[int, VcpReading]:
        if not codes:
            return {}
        args = [
            "--bus",
            str(display.bus),
            "getvcp",
            *(f"{code:02x}" for code in codes),
            "--terse",
        ]
        proc = self._exec(args, timeout=15)
        readings = parse_terse_vcp(proc.stdout)
        if proc.returncode != 0 and not readings:
            raise DdcutilError(f"读取显示器参数失败：{_error_detail(proc)}")
        return readings

    def write_vcp(self, display: Display, code: int, value: int) -> None:
        self._run(
            ["--bus", str(display.bus), "setvcp", f"{code:02x}", str(value), "--noverify"],
            timeout=15,
        )

    def _run(self, args: list[str], timeout: float) -> str:
        proc = self._exec(args, timeout)
        if proc.returncode != 0:
            raise DdcutilError(f"ddcutil 执行失败：{_error_detail(proc)}")
        return proc.stdout

    def _exec(self, args: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        env = system_env({"LC_ALL": "C", "LANG": "C"})
        try:
            return subprocess.run(
                [self._executable, *args],
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
            )
        except FileNotFoundError as exc:
            raise DdcutilError(f"找不到 ddcutil 可执行文件：{self._executable}") from exc
        except subprocess.TimeoutExpired as exc:
            raise DdcutilError(f"ddcutil 执行超时（{timeout:.0f} 秒）") from exc


def _error_detail(proc: subprocess.CompletedProcess[str]) -> str:
    lines = (proc.stderr or proc.stdout or "").strip().splitlines()
    if lines:
        return lines[-1]
    return f"退出码 {proc.returncode}"
