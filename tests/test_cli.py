from brightctl import cli
from brightctl.models.displays import Display
from brightctl.models.vcp import VcpReading
from brightctl.services.presets import PresetStore

DISPLAY = Display(
    number=1,
    bus=15,
    connector="card2-DP-3",
    manufacturer="LHC",
    model="P2510H PLUS",
    serial="0000000000000",
)


class FakeBackend:
    def __init__(self, displays: list[Display] | None = None) -> None:
        self.displays = displays or [DISPLAY]
        self.values = {0x10: 50, 0x60: 0x0F}
        self.writes: list[tuple[int, int]] = []

    def detect(self) -> list[Display]:
        return self.displays

    def capabilities(self, display):
        raise NotImplementedError

    def read_vcp(self, display, codes):
        readings = {}
        for code in codes:
            if code not in self.values:
                continue
            if code in (0x10, 0x12):
                readings[code] = VcpReading(code, "C", self.values[code], 100)
            else:
                readings[code] = VcpReading(code, "SNC", self.values[code])
        return readings

    def write_vcp(self, display, code, value):
        self.writes.append((code, value))
        self.values[code] = value

    def write_vcps(self, display, values):
        for code, value in values.items():
            self.writes.append((code, value))
            self.values[code] = value


def test_detect_lists_displays(capsys) -> None:
    assert cli.run(["detect"], backend=FakeBackend()) == 0
    out = capsys.readouterr().out
    assert "LHC P2510H PLUS" in out
    assert "/dev/i2c-15" in out


def test_get_continuous_value(capsys) -> None:
    assert cli.run(["get", "brightness"], backend=FakeBackend()) == 0
    assert "50 / 100" in capsys.readouterr().out


def test_get_reads_by_hex_code(capsys) -> None:
    assert cli.run(["get", "10"], backend=FakeBackend()) == 0
    assert "VCP 0x10" in capsys.readouterr().out


def test_set_absolute_value() -> None:
    backend = FakeBackend()
    assert cli.run(["set", "brightness", "80"], backend=backend) == 0
    assert backend.writes == [(0x10, 80)]


def test_set_relative_value_clamps() -> None:
    backend = FakeBackend()
    assert cli.run(["set", "brightness", "+5"], backend=backend) == 0
    assert cli.run(["set", "brightness", "+1000"], backend=backend) == 0
    assert cli.run(["set", "brightness", "-200"], backend=backend) == 0
    assert backend.writes == [(0x10, 55), (0x10, 100), (0x10, 0)]


def test_set_enumerated_value_as_hex() -> None:
    backend = FakeBackend()
    assert cli.run(["set", "input", "0x11"], backend=backend) == 0
    assert backend.writes == [(0x60, 0x11)]


def test_set_unknown_code_fails(capsys) -> None:
    assert cli.run(["set", "zz", "1"], backend=FakeBackend()) == 1
    assert "无法识别" in capsys.readouterr().err


def test_multiple_displays_require_bus(capsys) -> None:
    other = Display(2, 16, "card2-HDMI-1", "DEL", "U2720Q", "ABC")
    assert cli.run(["get", "brightness"], backend=FakeBackend([DISPLAY, other])) == 1
    assert "--bus" in capsys.readouterr().err


def test_apply_preset(tmp_path, capsys) -> None:
    store = PresetStore(tmp_path / "presets.json")
    store.save("夜间", DISPLAY, {0x10: 20, 0x60: 0x11})
    backend = FakeBackend()

    assert cli.run(["apply", "夜间", "--bus", "15"], backend=backend, store=store) == 0
    assert backend.writes == [(0x10, 20), (0x60, 0x11)]
    assert "已应用" in capsys.readouterr().out


def test_apply_missing_preset(tmp_path, capsys) -> None:
    store = PresetStore(tmp_path / "presets.json")
    assert cli.run(["apply", "不存在"], backend=FakeBackend(), store=store) == 1
    assert "没有名为" in capsys.readouterr().err


def test_list_presets(tmp_path, capsys) -> None:
    store = PresetStore(tmp_path / "presets.json")
    store.save("夜间", DISPLAY, {0x10: 20})
    assert cli.run(["presets"], backend=FakeBackend(), store=store) == 0
    assert "夜间（1 项）" in capsys.readouterr().out
