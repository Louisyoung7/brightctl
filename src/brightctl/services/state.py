from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from ..models.displays import Display
from ..models.vcp import Capabilities, VcpFeature, VcpReading, VcpValue
from .presets import display_key

_FORMAT_VERSION = 1


def default_state_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")
    return Path(base) / "brightctl" / "state.json"


@dataclass(frozen=True)
class DisplayState:
    caps: Capabilities
    core: dict[int, VcpReading] = field(default_factory=dict)
    details: dict[int, VcpReading] = field(default_factory=dict)


class DisplayStateStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_state_path()
        self._states: dict[str, DisplayState] = {}
        self._load()

    def load(self, display: Display) -> DisplayState | None:
        return self._states.get(display_key(display))

    def save_core(
        self, display: Display, caps: Capabilities, readings: dict[int, VcpReading]
    ) -> None:
        key = display_key(display)
        previous = self._states.get(key)
        details = previous.details if previous is not None and previous.caps == caps else {}
        self._states[key] = DisplayState(caps, dict(readings), details)
        self._flush()

    def save_details(self, display: Display, readings: dict[int, VcpReading]) -> None:
        key = display_key(display)
        previous = self._states.get(key)
        if previous is None:
            return
        self._states[key] = DisplayState(previous.caps, previous.core, dict(readings))
        self._flush()

    def _load(self) -> None:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for key, entry in payload.get("displays", {}).items():
            try:
                self._states[str(key)] = DisplayState(
                    caps=_parse_caps(entry["caps"]),
                    core=_parse_readings(entry.get("core", {})),
                    details=_parse_readings(entry.get("details", {})),
                )
            except (KeyError, TypeError, ValueError):
                continue

    def _flush(self) -> None:
        payload = {
            "version": _FORMAT_VERSION,
            "displays": {
                key: {
                    "caps": _caps_payload(state.caps),
                    "core": _readings_payload(state.core),
                    "details": _readings_payload(state.details),
                }
                for key, state in self._states.items()
            },
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".json.tmp")
        temp.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        os.replace(temp, self.path)


def _caps_payload(caps: Capabilities) -> dict:
    return {
        "model": caps.model,
        "mccs_version": caps.mccs_version,
        "features": [
            {
                "code": f"{feature.code:02X}",
                "name": feature.name,
                "values": [
                    {"value": f"{value.value:02X}", "name": value.name}
                    for value in feature.values
                ],
            }
            for feature in caps.features
        ],
    }


def _parse_caps(payload: dict) -> Capabilities:
    features = [
        VcpFeature(
            code=int(str(feature["code"]), 16),
            name=str(feature.get("name", "")),
            values=[
                VcpValue(
                    value=int(str(value["value"]), 16),
                    name=str(value.get("name", "")),
                )
                for value in feature.get("values", [])
            ],
        )
        for feature in payload.get("features", [])
    ]
    return Capabilities(
        model=_optional_str(payload.get("model")),
        mccs_version=_optional_str(payload.get("mccs_version")),
        features=features,
    )


def _readings_payload(readings: dict[int, VcpReading]) -> dict:
    return {
        f"{code:02X}": {
            "kind": reading.kind,
            "value": reading.value,
            "maximum": reading.maximum,
        }
        for code, reading in readings.items()
    }


def _parse_readings(payload: dict) -> dict[int, VcpReading]:
    readings: dict[int, VcpReading] = {}
    for code, reading in payload.items():
        maximum = reading.get("maximum")
        readings[int(str(code), 16)] = VcpReading(
            code=int(str(code), 16),
            kind=str(reading["kind"]),
            value=int(reading["value"]),
            maximum=int(maximum) if maximum is not None else None,
        )
    return readings


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text or None
