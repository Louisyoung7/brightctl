from __future__ import annotations

from typing import Protocol, Sequence

from ..models.displays import Display
from ..models.vcp import Capabilities, VcpReading


class MonitorBackend(Protocol):
    def detect(self) -> list[Display]: ...

    def capabilities(self, display: Display) -> Capabilities: ...

    def read_vcp(self, display: Display, codes: Sequence[int]) -> dict[int, VcpReading]: ...

    def write_vcp(self, display: Display, code: int, value: int) -> None: ...

    def write_vcps(self, display: Display, values: dict[int, int]) -> None: ...
