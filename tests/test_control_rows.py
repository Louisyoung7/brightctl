from PySide6.QtTest import QTest

from brightctl.ui.control_rows import ContinuousRow, EnumRow


def test_continuous_row_debounces_user_change(qapp) -> None:
    row = ContinuousRow("亮度", "%", 50, 100)
    seen = []
    row.valueCommitted.connect(seen.append)

    row._slider.setValue(70)
    QTest.qWait(250)

    assert seen == [70]
    assert row.value() == 70


def test_continuous_row_set_value_is_silent(qapp) -> None:
    row = ContinuousRow("亮度", "%", 50, 100)
    seen = []
    row.valueCommitted.connect(seen.append)

    row.set_value(80)
    QTest.qWait(200)

    assert seen == []
    assert row.value() == 80


def test_continuous_row_clamps_to_range(qapp) -> None:
    row = ContinuousRow("亮度", "%", 50, 100)

    row.set_value(500)

    assert row.value() == 100


def test_continuous_row_stepper_commits(qapp) -> None:
    row = ContinuousRow("亮度", "%", 50, 100)
    seen = []
    row.valueCommitted.connect(seen.append)

    row._stepper._up.click()
    QTest.qWait(250)

    assert seen == [51]
    assert row.value() == 51


def test_enum_row_returns_and_sets_known_value(qapp) -> None:
    row = EnumRow("输入源", [(0x0F, "DisplayPort-1"), (0x11, "HDMI-1")], 0x0F)

    assert row.value() == 0x0F
    row.set_value(0x11)
    assert row.value() == 0x11


def test_enum_row_adds_unknown_value(qapp) -> None:
    row = EnumRow("输入源", [(0x0F, "DisplayPort-1")], 0x0F)

    row.set_value(0x05)

    assert row.value() == 0x05
