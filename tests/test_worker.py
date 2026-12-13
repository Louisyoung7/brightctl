from PySide6.QtCore import QEventLoop, QTimer

from brightctl.models.displays import Display
from brightctl.models.vcp import Capabilities, VcpFeature, VcpReading
from brightctl.services.worker import DeviceWorker

DISPLAY = Display(
    number=1,
    bus=15,
    connector="card2-DP-3",
    manufacturer="LHC",
    model="P2510H PLUS",
    serial="0000000000000",
)


class FakeBackend:
    def __init__(self) -> None:
        self.values = {0x10: 50, 0x12: 40, 0x60: 0x0F}
        self.writes: list[tuple[int, int]] = []
        self.fail_codes: set[int] = set()
        self.detect_calls = 0

    def detect(self) -> list[Display]:
        self.detect_calls += 1
        return [DISPLAY]

    def capabilities(self, display: Display) -> Capabilities:
        return Capabilities(
            "MNT245",
            "2.1",
            [
                VcpFeature(0x10, "Brightness"),
                VcpFeature(0x12, "Contrast"),
                VcpFeature(0x60, "Input Source"),
            ],
        )

    def read_vcp(self, display: Display, codes):
        readings = {}
        for code in codes:
            if code not in self.values:
                continue
            if code == 0x60:
                readings[code] = VcpReading(code, "SNC", self.values[code])
            else:
                readings[code] = VcpReading(code, "C", self.values[code], 100)
        return readings

    def write_vcp(self, display: Display, code: int, value: int) -> None:
        if code in self.fail_codes:
            raise RuntimeError("boom")
        self.writes.append((code, value))
        self.values[code] = value

    def write_vcps(self, display: Display, values: dict[int, int]) -> None:
        failures = []
        for code, value in values.items():
            if code in self.fail_codes:
                failures.append(f"0x{code:02X}: boom")
                continue
            self.writes.append((code, value))
            self.values[code] = value
        if failures:
            raise RuntimeError("；".join(failures))


def test_load_emits_capabilities_and_readings() -> None:
    worker = DeviceWorker(FakeBackend())
    events = []
    worker.loaded.connect(lambda *args: events.append(args))

    worker._load(DISPLAY)

    display, caps, readings = events[0]
    assert display == DISPLAY
    assert len(caps.features) == 3
    assert readings[0x10].value == 50
    assert readings[0x60].kind == "SNC"


def test_apply_writes_all_values() -> None:
    backend = FakeBackend()
    worker = DeviceWorker(backend)
    events = []
    worker.apply_finished.connect(lambda *args: events.append(args))

    worker._apply(DISPLAY, {0x10: 20, 0x12: 30})

    assert events == [(True, "")]
    assert backend.writes == [(0x10, 20), (0x12, 30)]


def test_apply_reports_failures_and_continues() -> None:
    backend = FakeBackend()
    backend.fail_codes = {0x12}
    worker = DeviceWorker(backend)
    events = []
    worker.apply_finished.connect(lambda *args: events.append(args))

    worker._apply(DISPLAY, {0x10: 20, 0x12: 30, 0x60: 0x11})

    ok, message = events[0]
    assert ok is False
    assert "0x12" in message and "boom" in message
    assert backend.writes == [(0x10, 20), (0x60, 0x11)]


def test_read_emits_requested_values() -> None:
    worker = DeviceWorker(FakeBackend())
    events = []
    worker.values_ready.connect(lambda *args: events.append(args))

    worker._read(DISPLAY, [0x10, 0x60])

    display, readings = events[0]
    assert display == DISPLAY
    assert set(readings) == {0x10, 0x60}


def test_worker_processes_queue_in_thread(qapp) -> None:
    backend = FakeBackend()
    worker = DeviceWorker(backend)
    loop = QEventLoop()
    worker.detected.connect(lambda _displays: loop.quit())

    worker.start()
    worker.request_detect()
    QTimer.singleShot(5000, loop.quit)
    loop.exec()

    worker.shutdown()
    worker._thread.join(5)

    assert not worker._thread.is_alive()
    assert backend.detect_calls == 1
