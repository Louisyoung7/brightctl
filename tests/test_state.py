from brightctl.models.displays import Display
from brightctl.models.vcp import Capabilities, VcpFeature, VcpReading, VcpValue
from brightctl.services.state import DisplayStateStore

DISPLAY = Display(
    number=1,
    bus=15,
    connector="card2-DP-3",
    manufacturer="LHC",
    model="P2510H PLUS",
    serial="0000000000000",
)

CAPS = Capabilities(
    "P2510H PLUS",
    "2.1",
    [
        VcpFeature(0x10, "Brightness"),
        VcpFeature(0x60, "Input Source", [VcpValue(0x0F, "DisplayPort-1")]),
        VcpFeature(0x02, "New Control Value"),
    ],
)
CORE = {
    0x10: VcpReading(0x10, "C", 42, 100),
    0x60: VcpReading(0x60, "SNC", 0x0F),
}
DETAILS = {0x02: VcpReading(0x02, "CNC", 2)}


def test_state_roundtrip(tmp_path) -> None:
    path = tmp_path / "state.json"
    store = DisplayStateStore(path)
    store.save_core(DISPLAY, CAPS, CORE)
    store.save_details(DISPLAY, DETAILS)

    state = DisplayStateStore(path).load(DISPLAY)

    assert state is not None
    assert state.caps == CAPS
    assert state.core == CORE
    assert state.details == DETAILS


def test_save_core_keeps_details_when_caps_match(tmp_path) -> None:
    store = DisplayStateStore(tmp_path / "state.json")
    store.save_core(DISPLAY, CAPS, CORE)
    store.save_details(DISPLAY, DETAILS)

    store.save_core(DISPLAY, CAPS, {**CORE, 0x10: VcpReading(0x10, "C", 50, 100)})

    state = store.load(DISPLAY)
    assert state is not None
    assert state.details == DETAILS


def test_save_core_drops_details_when_caps_change(tmp_path) -> None:
    store = DisplayStateStore(tmp_path / "state.json")
    store.save_core(DISPLAY, CAPS, CORE)
    store.save_details(DISPLAY, DETAILS)

    changed = Capabilities("P2510H PLUS", "2.1", [VcpFeature(0x10, "Brightness")])
    store.save_core(DISPLAY, changed, CORE)

    state = store.load(DISPLAY)
    assert state is not None
    assert state.details == {}


def test_save_details_without_core_is_ignored(tmp_path) -> None:
    store = DisplayStateStore(tmp_path / "state.json")
    store.save_details(DISPLAY, DETAILS)

    assert store.load(DISPLAY) is None
