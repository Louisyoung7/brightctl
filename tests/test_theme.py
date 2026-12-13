from brightctl.ui import theme
from brightctl.ui.icons import themed_icon
from brightctl.ui.tray_icon import make_app_icon


def test_token_sets_are_distinct_and_complete() -> None:
    assert theme.LIGHT.name != theme.DARK.name
    assert theme.LIGHT.bg != theme.DARK.bg
    assert theme.LIGHT.surface != theme.DARK.surface
    for tokens in (theme.LIGHT, theme.DARK):
        for color in (
            tokens.bg,
            tokens.surface,
            tokens.border,
            tokens.text,
            tokens.text_secondary,
            tokens.text_muted,
            tokens.accent,
            tokens.accent_text,
            tokens.danger,
        ):
            assert color.startswith("#") and len(color) == 7


def test_build_stylesheet_substitutes_tokens() -> None:
    light = theme.build_stylesheet(theme.LIGHT)
    dark = theme.build_stylesheet(theme.DARK)

    assert theme.LIGHT.accent in light
    assert theme.DARK.accent in dark
    assert "QSlider::handle:horizontal" in light
    assert "$" not in light and "$" not in dark


def test_detect_dark_returns_bool(qapp) -> None:
    assert isinstance(theme.detect_dark(qapp), bool)


def test_apply_theme_installs_stylesheet_and_palette(qapp) -> None:
    manager = theme.apply_theme(qapp)

    assert qapp.styleSheet() == theme.build_stylesheet(theme.current_tokens())
    assert qapp.palette().color(qapp.palette().ColorRole.Window).isValid()
    assert manager.parent() is qapp


def test_themed_icon_renders(qapp) -> None:
    icon = themed_icon("settings")

    assert not icon.isNull()
    assert not icon.pixmap(18, 18).isNull()


def test_app_icon_renders(qapp) -> None:
    icon = make_app_icon(64)

    assert not icon.isNull()
    assert not icon.pixmap(64, 64).isNull()
