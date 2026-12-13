from __future__ import annotations

import argparse
import sys
from typing import Sequence

from . import __version__
from .backends.base import MonitorBackend
from .backends.ddcutil_cli import DdcutilCLI, DdcutilError
from .models import catalog
from .models.displays import Display
from .services.presets import PresetStore

COMMANDS = {"detect", "get", "set", "apply", "presets"}

ALIASES = {
    "brightness": 0x10,
    "contrast": 0x12,
    "volume": 0x62,
    "input": 0x60,
    "preset": 0x14,
    "sharpness": 0x87,
    "red": 0x16,
    "green": 0x18,
    "blue": 0x1A,
    "language": 0xCC,
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="brightctl",
        description="外接显示器 DDC/CI 控制工具（不带参数时启动图形界面）",
        epilog="""示例：
  brightctl detect
  brightctl get brightness
  brightctl set brightness 80
  brightctl set brightness +5
  brightctl set 0x10 80 --bus 15
  brightctl apply 夜间""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version", "-V", action="version", version=f"brightctl {__version__}"
    )
    sub = parser.add_subparsers(dest="command", metavar="命令")

    detect = sub.add_parser("detect", help="列出支持 DDC/CI 的显示器")
    detect.add_argument("--bus", type=int, help="仅显示指定 I2C 总线")

    get = sub.add_parser("get", help="读取单个 VCP 特性")
    get.add_argument("code", help="VCP 码（十六进制，如 10）或名称（如 brightness）")
    get.add_argument("--bus", type=int, help="显示器 I2C 总线号")

    set_ = sub.add_parser("set", help="设置 VCP 特性")
    set_.add_argument("code", help="VCP 码（十六进制，如 10）或名称（如 brightness）")
    set_.add_argument(
        "value", help="目标值（十进制或 0x 十六进制），或 +N/-N 做相对调整"
    )
    set_.add_argument("--bus", type=int, help="显示器 I2C 总线号")

    apply_ = sub.add_parser("apply", help="应用已保存的预设")
    apply_.add_argument("name", help="预设名称")
    apply_.add_argument("--bus", type=int, help="显示器 I2C 总线号")

    presets = sub.add_parser("presets", help="列出当前显示器的预设")
    presets.add_argument("--bus", type=int, help="显示器 I2C 总线号")

    return parser


def run(
    argv: Sequence[str],
    backend: MonitorBackend | None = None,
    store: PresetStore | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv))
    if args.command is None:
        parser.print_help()
        return 0

    backend = backend or DdcutilCLI()
    try:
        if args.command == "detect":
            return _detect(backend, args.bus)
        display = _select_display(backend, args.bus)
        if args.command == "get":
            return _get(backend, display, args.code)
        if args.command == "set":
            return _set(backend, display, args.code, args.value)
        store = store or PresetStore()
        if args.command == "presets":
            return _list_presets(store, display)
        if args.command == "apply":
            return _apply(store, backend, display, args.name)
    except (DdcutilError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 1


def parse_code(token: str) -> int:
    key = token.strip().lower()
    if key in ALIASES:
        return ALIASES[key]
    try:
        code = int(key, 16)
    except ValueError:
        raise ValueError(f"无法识别的 VCP 码：{token}") from None
    if not 0 <= code <= 0xFF:
        raise ValueError(f"VCP 码超出范围：{token}")
    return code


def parse_value(token: str) -> tuple[int, bool]:
    token = token.strip()
    try:
        if token[:1] in ("+", "-"):
            return int(token, 10), True
        return int(token, 0), False
    except ValueError:
        raise ValueError(f"无效数值：{token}") from None


def _detect(backend: MonitorBackend, bus: int | None) -> int:
    displays = backend.detect()
    if bus is not None:
        displays = [display for display in displays if display.bus == bus]
    if not displays:
        print("未发现支持 DDC/CI 的显示器", file=sys.stderr)
        return 1
    for display in displays:
        print(f"{display.number}: {display.label}  {display.connector}  /dev/i2c-{display.bus}")
    return 0


def _select_display(backend: MonitorBackend, bus: int | None) -> Display:
    displays = backend.detect()
    if bus is not None:
        for display in displays:
            if display.bus == bus:
                return display
        raise ValueError(f"没有总线号为 {bus} 的显示器（可用 brightctl detect 查看）")
    if not displays:
        raise ValueError("未发现支持 DDC/CI 的显示器")
    if len(displays) > 1:
        buses = "、".join(str(display.bus) for display in displays)
        raise ValueError(f"发现多台显示器，请用 --bus 指定（{buses}）")
    return displays[0]


def _get(backend: MonitorBackend, display: Display, code_token: str) -> int:
    code = parse_code(code_token)
    reading = backend.read_vcp(display, [code]).get(code)
    if reading is None:
        print(f"VCP 0x{code:02X} 读取失败或不支持", file=sys.stderr)
        return 1
    name = catalog.feature_name(code, "")
    if reading.kind == "C":
        print(f"VCP 0x{code:02X} {name}: {reading.value} / {reading.maximum or '?'}")
    else:
        print(f"VCP 0x{code:02X} {name}: 0x{reading.value:02X}")
    return 0


def _set(backend: MonitorBackend, display: Display, code_token: str, value_token: str) -> int:
    code = parse_code(code_token)
    value, relative = parse_value(value_token)
    if relative:
        reading = backend.read_vcp(display, [code]).get(code)
        if reading is None:
            raise ValueError(f"无法读取 VCP 0x{code:02X} 的当前值，不能做相对调整")
        maximum = reading.maximum if reading.maximum is not None else 255
        value = max(0, min(maximum, reading.value + value))
    backend.write_vcp(display, code, value)
    return 0


def _list_presets(store: PresetStore, display: Display) -> int:
    presets = store.for_display(display)
    if not presets:
        print("（无预设）")
        return 0
    for preset in presets:
        print(f"{preset.name}（{len(preset.values)} 项）")
    return 0


def _apply(
    store: PresetStore, backend: MonitorBackend, display: Display, name: str
) -> int:
    matching = [preset for preset in store.for_display(display) if preset.name == name]
    if not matching:
        raise ValueError(f"显示器没有名为「{name}」的预设")
    preset = matching[0]
    failures = []
    for code, value in preset.values.items():
        try:
            backend.write_vcp(display, code, value)
        except DdcutilError as exc:
            failures.append(f"0x{code:02X}: {exc}")
    if failures:
        print("部分设置失败：\n  " + "\n  ".join(failures), file=sys.stderr)
        return 1
    print(f"已应用预设「{name}」（{len(preset.values)} 项）")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    return run(sys.argv[1:] if argv is None else argv)


if __name__ == "__main__":
    raise SystemExit(main())
