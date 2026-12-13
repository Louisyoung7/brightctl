from __future__ import annotations

import threading

import pyudev
from PySide6.QtCore import QObject, Signal


class HotplugMonitor(QObject):
    connector_changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run, name="brightctl-hotplug", daemon=True
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        try:
            context = pyudev.Context()
            monitor = pyudev.Monitor.from_netlink(context)
            monitor.filter_by(subsystem="drm")
        except Exception:
            return
        while not self._stop.is_set():
            device = monitor.poll(timeout=1)
            if device is None:
                continue
            if device.action in ("add", "remove", "change"):
                self.connector_changed.emit()
