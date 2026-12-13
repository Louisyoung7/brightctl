from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from ..models.displays import Display

_FORMAT_VERSION = 1


def default_presets_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    return Path(base) / "brightctl" / "presets.json"


def display_key(display: Display) -> str:
    serial = display.serial.strip()
    if serial and set(serial) != {"0"}:
        parts = [display.manufacturer, display.model, serial]
    elif display.model:
        parts = [display.manufacturer, display.model]
    else:
        parts = [f"bus-{display.bus}"]
    return "|".join(part.strip() for part in parts if part.strip())


@dataclass(frozen=True)
class Preset:
    name: str
    display_key: str
    values: dict[int, int] = field(default_factory=dict)


class PresetStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_presets_path()
        self._presets: list[Preset] = []
        self._load()

    def _load(self) -> None:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for entry in payload.get("presets", []):
            try:
                values = {
                    int(code, 16): int(value)
                    for code, value in entry.get("values", {}).items()
                }
                self._presets.append(
                    Preset(
                        name=str(entry["name"]),
                        display_key=str(entry["display"]),
                        values=values,
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue

    def _flush(self) -> None:
        payload = {
            "version": _FORMAT_VERSION,
            "presets": [
                {
                    "name": preset.name,
                    "display": preset.display_key,
                    "values": {f"{code:02X}": value for code, value in preset.values.items()},
                }
                for preset in self._presets
            ],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".json.tmp")
        temp.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        os.replace(temp, self.path)

    def for_display(self, display: Display) -> list[Preset]:
        key = display_key(display)
        return [preset for preset in self._presets if preset.display_key == key]

    def save(self, name: str, display: Display, values: dict[int, int]) -> Preset:
        key = display_key(display)
        preset = Preset(name=name, display_key=key, values=dict(values))
        self._presets = [
            existing
            for existing in self._presets
            if not (existing.name == name and existing.display_key == key)
        ]
        self._presets.append(preset)
        self._flush()
        return preset

    def delete(self, name: str, display: Display) -> bool:
        key = display_key(display)
        remaining = [
            preset
            for preset in self._presets
            if not (preset.name == name and preset.display_key == key)
        ]
        if len(remaining) == len(self._presets):
            return False
        self._presets = remaining
        self._flush()
        return True
