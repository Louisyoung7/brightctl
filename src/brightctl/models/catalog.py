from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VcpInfo:
    name: str
    unit: str = ""
    priority: int = 100
    readonly: bool = False


_KNOWN: dict[int, VcpInfo] = {
    0x10: VcpInfo("亮度", "%", 10),
    0x12: VcpInfo("对比度", "%", 20),
    0x62: VcpInfo("音量", "%", 30),
    0x60: VcpInfo("输入源", "", 40),
    0x14: VcpInfo("色温预设", "", 50),
    0x16: VcpInfo("红色增益", "", 60),
    0x18: VcpInfo("绿色增益", "", 70),
    0x1A: VcpInfo("蓝色增益", "", 80),
    0x87: VcpInfo("锐度", "", 90),
    0xD6: VcpInfo("电源模式", "", 95),
    0xCC: VcpInfo("OSD 语言", "", 200),
    0x02: VcpInfo("新控制值", "", 900, readonly=True),
    0x04: VcpInfo("恢复出厂设置", "", 900, readonly=True),
    0x05: VcpInfo("恢复亮度/对比度默认值", "", 900, readonly=True),
    0x08: VcpInfo("恢复颜色默认值", "", 900, readonly=True),
    0xDF: VcpInfo("VCP 版本", "", 900, readonly=True),
    0xAC: VcpInfo("行频", "Hz", 900, readonly=True),
    0xAE: VcpInfo("场频", "Hz", 900, readonly=True),
    0xB6: VcpInfo("显示技术", "", 900, readonly=True),
    0xC6: VcpInfo("应用使能密钥", "", 900, readonly=True),
    0xC8: VcpInfo("显示控制器类型", "", 900, readonly=True),
    0xC9: VcpInfo("固件版本", "", 900, readonly=True),
}


def feature_name(code: int, fallback: str) -> str:
    info = _KNOWN.get(code)
    if info is not None:
        return info.name
    if not fallback or fallback.lower() == "unrecognized feature":
        return f"特性 {code:02X}"
    return fallback


def unit_for(code: int) -> str:
    info = _KNOWN.get(code)
    return info.unit if info else ""


def sort_key(code: int) -> tuple[int, int]:
    info = _KNOWN.get(code)
    return (info.priority if info else 100, code)


def is_readonly(code: int) -> bool:
    info = _KNOWN.get(code)
    return info.readonly if info else False


def is_control(code: int) -> bool:
    info = _KNOWN.get(code)
    return info is not None and not info.readonly


GROUP_ORDER: tuple[str, ...] = ("图像", "色彩", "音频", "输入", "系统", "信息", "其他")

_GROUPS: dict[int, str] = {
    0x10: "图像",
    0x12: "图像",
    0x87: "图像",
    0x14: "色彩",
    0x16: "色彩",
    0x18: "色彩",
    0x1A: "色彩",
    0x62: "音频",
    0x60: "输入",
    0xD6: "系统",
    0xCC: "系统",
}


def group_for(code: int) -> str:
    if code in _GROUPS:
        return _GROUPS[code]
    info = _KNOWN.get(code)
    if info is not None and info.readonly:
        return "信息"
    return "其他"



def control_choices() -> list[tuple[int, VcpInfo]]:
    return sorted(
        ((code, info) for code, info in _KNOWN.items() if not info.readonly),
        key=lambda item: (item[1].priority, item[0]),
    )

