from __future__ import annotations

import re

from ..models.displays import Display
from ..models.vcp import Capabilities, VcpFeature, VcpReading, VcpValue

_DISPLAY_HEADER_RE = re.compile(r"^Display\s+(\d+)\s*$")
_FIELD_RE = re.compile(r"^\s+([^:]+):\s*(.*)$")
_FEATURE_RE = re.compile(r"^\s{3}Feature:\s*([0-9A-Fa-f]{2})\s*(?:\((.*)\))?\s*$")
_VALUE_ENTRY_RE = re.compile(r"^([0-9A-Fa-f]{2}):\s*(.*)$")
_TERSE_RE = re.compile(r"^VCP\s+([0-9A-Fa-f]{2})\s+(C|SNC|CNC|T|DD)\s+(.+?)\s*$")


def parse_detect_brief(text: str) -> list[Display]:
    displays: list[Display] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [line for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        header = _DISPLAY_HEADER_RE.match(lines[0].strip())
        if header is None:
            continue  # "Invalid display" blocks and any noise
        fields = {}
        for line in lines[1:]:
            match = _FIELD_RE.match(line)
            if match:
                fields[match.group(1).strip()] = match.group(2).strip()
        bus = _parse_bus(fields.get("I2C bus", ""))
        if bus is None:
            continue
        manufacturer, model, serial = _split_monitor(fields.get("Monitor", ""))
        displays.append(
            Display(
                number=int(header.group(1)),
                bus=bus,
                connector=fields.get("DRM connector", ""),
                manufacturer=manufacturer,
                model=model,
                serial=serial,
            )
        )
    return displays


def parse_capabilities(text: str) -> Capabilities:
    model: str | None = None
    mccs_version: str | None = None
    features: list[VcpFeature] = []
    current: VcpFeature | None = None
    in_features = False
    in_values = False

    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped:
            continue
        if not in_features:
            match = re.match(r"^Model:\s*(.*)$", raw)
            if match:
                model = match.group(1).strip() or None
                continue
            match = re.match(r"^MCCS version:\s*(.*)$", raw)
            if match:
                mccs_version = match.group(1).strip() or None
                continue
            if stripped == "VCP Features:":
                in_features = True
            continue

        indent = len(raw) - len(raw.lstrip())
        if indent <= 3:
            current = None
            in_values = False
            match = _FEATURE_RE.match(raw)
            if match:
                current = VcpFeature(
                    code=int(match.group(1), 16),
                    name=(match.group(2) or "").strip(),
                )
                features.append(current)
            continue

        if current is None:
            continue

        if stripped.startswith("Values:"):
            in_values = True
            continue
        if in_values:
            match = _VALUE_ENTRY_RE.match(stripped)
            if match:
                current.values.append(
                    VcpValue(value=int(match.group(1), 16), name=match.group(2).strip())
                )
                continue
        if indent <= 6:
            in_values = False

    return Capabilities(model=model, mccs_version=mccs_version, features=features)


def parse_terse_vcp(text: str) -> dict[int, VcpReading]:
    readings: dict[int, VcpReading] = {}
    for line in text.splitlines():
        match = _TERSE_RE.match(line.strip())
        if match is None:
            continue
        kind = match.group(2)
        tokens = match.group(3).split()
        if not tokens:
            continue
        if kind == "CNC":
            value = _combine_bytes(tokens)
            maximum = None
        else:
            value = _parse_number(tokens[0])
            maximum = _parse_number(tokens[1]) if len(tokens) > 1 else None
        if value is None:
            continue
        code = int(match.group(1), 16)
        readings[code] = VcpReading(code=code, kind=kind, value=value, maximum=maximum)
    return readings


def _parse_bus(value: str) -> int | None:
    match = re.search(r"i2c-(\d+)\s*$", value)
    return int(match.group(1)) if match else None


def _split_monitor(value: str) -> tuple[str, str, str]:
    parts = value.split(":")
    parts += [""] * (3 - len(parts))
    return parts[0].strip(), parts[1].strip(), parts[2].strip()


def _parse_number(token: str) -> int | None:
    token = token.strip()
    try:
        if token[:1].lower() == "x":
            return int(token[1:], 16)
        return int(token)
    except ValueError:
        return None


def _combine_bytes(tokens: list[str]) -> int | None:
    value = 0
    for token in tokens:
        byte = _parse_number(token)
        if byte is None or not 0 <= byte <= 0xFF:
            return None
        value = (value << 8) | byte
    return value
