from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Display:
    number: int
    bus: int
    connector: str
    manufacturer: str
    model: str
    serial: str

    @property
    def label(self) -> str:
        name = f"{self.manufacturer} {self.model}".strip()
        return name or f"Display {self.number}"

    @property
    def subtitle(self) -> str:
        return f"{self.connector} · /dev/i2c-{self.bus}"
