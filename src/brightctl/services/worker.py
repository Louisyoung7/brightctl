from __future__ import annotations

import queue
import threading

from PySide6.QtCore import QObject, Signal

from ..backends.base import MonitorBackend
from ..models import catalog
from ..models.displays import Display
from ..models.vcp import Capabilities
from .settings import ControlOptions


class DeviceWorker(QObject):
    detected = Signal(object)
    partial_loaded = Signal(object, object, object)
    details_loaded = Signal(object, object)
    write_finished = Signal(int, bool, str)
    apply_finished = Signal(bool, str)
    values_ready = Signal(object, object)
    failed = Signal(str)

    def __init__(
        self,
        backend: MonitorBackend,
        parent: QObject | None = None,
        controls: ControlOptions | None = None,
    ) -> None:
        super().__init__(parent)
        self._backend = backend
        self._controls = controls or ControlOptions()
        self._caps: dict[int, Capabilities] = {}
        self._tasks: queue.Queue = queue.Queue()
        self._thread = threading.Thread(
            target=self._run, name="brightctl-ddc", daemon=True
        )

    def start(self) -> None:
        self._thread.start()

    def shutdown(self) -> None:
        self._tasks.put(None)

    def request_detect(self) -> None:
        self._tasks.put((self._detect, ()))

    def request_load(self, display: Display) -> None:
        self._tasks.put((self._load, (display,)))

    def request_details(self, display: Display) -> None:
        self._tasks.put((self._details, (display,)))

    def request_write(self, display: Display, code: int, value: int) -> None:
        self._tasks.put((self._write, (display, code, value)))

    def request_apply(self, display: Display, values: dict[int, int]) -> None:
        self._tasks.put((self._apply, (display, dict(values))))

    def request_read(self, display: Display, codes: list[int]) -> None:
        self._tasks.put((self._read, (display, list(codes))))

    def _run(self) -> None:
        while True:
            task = self._tasks.get()
            if task is None:
                return
            fn, args = task
            try:
                fn(*args)
            except Exception as exc:
                self.failed.emit(str(exc))

    def _detect(self) -> None:
        self.detected.emit(self._backend.detect())

    def _load(self, display: Display) -> None:
        caps = self._backend.capabilities(display)
        self._caps[display.bus] = caps
        codes = [
            feature.code
            for feature in caps.features
            if catalog.is_control(feature.code) and self._controls.is_enabled(feature.code)
        ]
        readings = self._backend.read_vcp(display, codes)
        self.partial_loaded.emit(display, caps, readings)

    def _details(self, display: Display) -> None:
        caps = self._caps.get(display.bus)
        if caps is None:
            caps = self._backend.capabilities(display)
            self._caps[display.bus] = caps
        codes = [
            feature.code for feature in caps.features if not catalog.is_control(feature.code)
        ]
        self.details_loaded.emit(display, self._backend.read_vcp(display, codes))

    def _write(self, display: Display, code: int, value: int) -> None:
        try:
            self._backend.write_vcp(display, code, value)
        except Exception as exc:
            self.write_finished.emit(code, False, str(exc))
            return
        self.write_finished.emit(code, True, "")

    def _apply(self, display: Display, values: dict[int, int]) -> None:
        try:
            self._backend.write_vcps(display, values)
        except Exception as exc:
            self.apply_finished.emit(False, str(exc))
            return
        self.apply_finished.emit(True, "")

    def _read(self, display: Display, codes: list[int]) -> None:
        self.values_ready.emit(display, self._backend.read_vcp(display, codes))
