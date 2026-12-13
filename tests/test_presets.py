from brightctl.models.displays import Display
from brightctl.services.presets import PresetStore, display_key

DISPLAY = Display(
    number=1,
    bus=15,
    connector="card2-DP-3",
    manufacturer="LHC",
    model="P2510H PLUS",
    serial="0000000000000",
)


def test_display_key_ignores_zero_serial() -> None:
    assert display_key(DISPLAY) == "LHC|P2510H PLUS"


def test_preset_store_roundtrip(tmp_path) -> None:
    path = tmp_path / "presets.json"
    store = PresetStore(path)
    store.save("夜间", DISPLAY, {0x10: 20, 0x12: 40})

    reloaded = PresetStore(path)
    presets = reloaded.for_display(DISPLAY)

    assert len(presets) == 1
    assert presets[0].name == "夜间"
    assert presets[0].values == {0x10: 20, 0x12: 40}


def test_preset_save_overwrites_same_name(tmp_path) -> None:
    store = PresetStore(tmp_path / "presets.json")
    store.save("工作", DISPLAY, {0x10: 80})
    store.save("工作", DISPLAY, {0x10: 60})

    presets = store.for_display(DISPLAY)
    assert len(presets) == 1
    assert presets[0].values == {0x10: 60}


def test_preset_delete(tmp_path) -> None:
    path = tmp_path / "presets.json"
    store = PresetStore(path)
    store.save("夜间", DISPLAY, {0x10: 20})

    assert store.delete("夜间", DISPLAY) is True
    assert PresetStore(path).for_display(DISPLAY) == []
    assert store.delete("不存在", DISPLAY) is False


def test_preset_store_isolated_per_display(tmp_path) -> None:
    other = Display(
        number=2,
        bus=16,
        connector="card2-HDMI-1",
        manufacturer="DEL",
        model="U2720Q",
        serial="ABC123",
    )
    store = PresetStore(tmp_path / "presets.json")
    store.save("夜间", DISPLAY, {0x10: 20})
    store.save("夜间", other, {0x10: 90})

    assert store.for_display(DISPLAY)[0].values == {0x10: 20}
    assert store.for_display(other)[0].values == {0x10: 90}


def test_preset_store_tolerates_corrupt_file(tmp_path) -> None:
    path = tmp_path / "presets.json"
    path.write_text("{not json", encoding="utf-8")

    assert PresetStore(path).for_display(DISPLAY) == []
