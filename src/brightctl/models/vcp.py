from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class VcpValue:
    value: int
    name: str


@dataclass(frozen=True)
class VcpFeature:
    code: int
    name: str
    values: list[VcpValue] = field(default_factory=list)


@dataclass(frozen=True)
class Capabilities:
    model: str | None
    mccs_version: str | None
    features: list[VcpFeature]


@dataclass(frozen=True)
class VcpReading:
    code: int
    kind: str
    value: int
    maximum: int | None = None
