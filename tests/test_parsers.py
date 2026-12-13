from brightctl.backends.ddcutil_output import (
    parse_capabilities,
    parse_detect_brief,
    parse_terse_vcp,
)

DETECT_BRIEF = """Display 1
   I2C bus:          /dev/i2c-15
   DRM connector:    card2-DP-3
   Monitor:          LHC:P2510H PLUS:0000000000000

Invalid display
   I2C bus:          /dev/i2c-17
   DRM connector:    card2-eDP-1
   Monitor:          AUO:B160QAN02.7:
"""

CAPABILITIES = """Model: MNT245
MCCS version: 2.1
Commands:
   Op Code: 01 (VCP Request)
   Op Code: 02 (VCP Response)
   Op Code: 03 (VCP Set)
VCP Features:
   Feature: 02 (New control value)
   Feature: 04 (Restore factory defaults)
   Feature: 10 (Brightness)
   Feature: 12 (Contrast)
   Feature: 14 (Select color preset)
      Values:
         05: 6500 K
         06: 7500 K
         08: 9300 K
         0b: User 1
         0c: User 2
         0d: User 3
   Feature: 16 (Video gain: Red)
   Feature: 18 (Video gain: Green)
   Feature: 1A (Video gain: Blue)
   Feature: 60 (Input Source)
      Values:
         0f: DisplayPort-1
         11: HDMI-1
   Feature: 62 (Audio speaker volume)
   Feature: A8 (Unrecognized feature)
   Feature: CC (OSD Language)
      Values:
         02: English
         0d: Chinese (simplified / Kantai)
"""

TERSE = """VCP 10 C 49 100
VCP 12 C 0 100
VCP 60 SNC x0f
VCP 62 C 50 100
VCP 02 CNC x00 x02 x00 x02
VCP 87 ERR
"""


def test_detect_brief_skips_invalid_displays() -> None:
    displays = parse_detect_brief(DETECT_BRIEF)

    assert len(displays) == 1
    display = displays[0]
    assert display.number == 1
    assert display.bus == 15
    assert display.connector == "card2-DP-3"
    assert display.manufacturer == "LHC"
    assert display.model == "P2510H PLUS"
    assert display.label == "LHC P2510H PLUS"


def test_capabilities_model_version_and_features() -> None:
    caps = parse_capabilities(CAPABILITIES)

    assert caps.model == "MNT245"
    assert caps.mccs_version == "2.1"
    codes = {feature.code for feature in caps.features}
    assert {0x10, 0x12, 0x60, 0x62, 0x14, 0xA8} <= codes


def test_capabilities_parses_enumerated_values() -> None:
    caps = parse_capabilities(CAPABILITIES)
    features = {feature.code: feature for feature in caps.features}

    presets = features[0x14]
    assert presets.name == "Select color preset"
    assert {value.value for value in presets.values} == {0x05, 0x06, 0x08, 0x0B, 0x0C, 0x0D}
    assert presets.values[0].name == "6500 K"

    inputs = features[0x60]
    assert [(value.value, value.name) for value in inputs.values] == [
        (0x0F, "DisplayPort-1"),
        (0x11, "HDMI-1"),
    ]


def test_capabilities_keeps_unrecognized_feature() -> None:
    caps = parse_capabilities(CAPABILITIES)
    features = {feature.code: feature for feature in caps.features}

    assert features[0xA8].name == "Unrecognized feature"


def test_terse_vcp_parses_continuous_and_enumerated() -> None:
    readings = parse_terse_vcp(TERSE)

    assert readings[0x10].kind == "C"
    assert readings[0x10].value == 49
    assert readings[0x10].maximum == 100
    assert readings[0x60].kind == "SNC"
    assert readings[0x60].value == 0x0F
    assert readings[0x60].maximum is None
    assert readings[0x02].kind == "CNC"
    assert readings[0x02].value == 0x00020002
    assert readings[0x02].maximum is None
    assert 0x87 not in readings


CAPABILITIES_WITH_TYPES = """Model: T
MCCS version: 2.1
VCP Features:
   Feature: 10 (Brightness)
      Type: Continuous
   Feature: 60 (Input Source)
      Type: Non-continuous
      Values:
         0f: DisplayPort-1
         11: HDMI-1
"""


def test_capabilities_ignores_feature_type_lines() -> None:
    caps = parse_capabilities(CAPABILITIES_WITH_TYPES)

    features = {feature.code: feature for feature in caps.features}
    assert set(features) == {0x10, 0x60}
    assert features[0x10].values == []
    assert [value.name for value in features[0x60].values] == [
        "DisplayPort-1",
        "HDMI-1",
    ]


def test_detect_skips_blocks_without_i2c_bus() -> None:
    text = """Display 1
   DRM connector:    card2-DP-3
   Monitor:          LHC:P2510H PLUS:0
"""

    assert parse_detect_brief(text) == []
