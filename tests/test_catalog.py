from brightctl.models import catalog


def test_known_feature_uses_chinese_name() -> None:
    assert catalog.feature_name(0x10, "Brightness") == "亮度"


def test_unrecognized_feature_falls_back_to_code() -> None:
    assert catalog.feature_name(0xA8, "Unrecognized feature") == "特性 A8"


def test_unknown_feature_keeps_vendor_name() -> None:
    assert catalog.feature_name(0xEE, "Vendor specific thing") == "Vendor specific thing"


def test_readonly_flags() -> None:
    assert catalog.is_readonly(0xAC) is True
    assert catalog.is_readonly(0x10) is False
    assert catalog.is_readonly(0xEE) is False


def test_sort_priority_puts_common_controls_first() -> None:
    codes = [0xAC, 0x12, 0x10, 0x60]
    assert sorted(codes, key=catalog.sort_key) == [0x10, 0x12, 0x60, 0xAC]


def test_units() -> None:
    assert catalog.unit_for(0x62) == "%"
    assert catalog.unit_for(0x60) == ""


def test_group_for_known_controls() -> None:
    assert catalog.group_for(0x10) == "图像"
    assert catalog.group_for(0x1A) == "色彩"
    assert catalog.group_for(0x62) == "音频"
    assert catalog.group_for(0x60) == "输入"
    assert catalog.group_for(0xCC) == "系统"


def test_group_for_readonly_and_unknown() -> None:
    assert catalog.group_for(0xAC) == "信息"
    assert catalog.group_for(0xEE) == "其他"


def test_every_known_code_has_a_known_group() -> None:
    for code in catalog._KNOWN:
        assert catalog.group_for(code) in catalog.GROUP_ORDER
