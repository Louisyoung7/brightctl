from __future__ import annotations

from dataclasses import asdict, dataclass
from string import Template

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True)
class Tokens:
    name: str
    bg: str
    surface: str
    surface_hover: str
    border: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    accent_text: str
    danger: str


LIGHT = Tokens(
    name="light",
    bg="#f7f7f8",
    surface="#ffffff",
    surface_hover="#f0f0f2",
    border="#e4e4e7",
    text="#1c1c1e",
    text_secondary="#6e6e76",
    text_muted="#a1a1a8",
    accent="#f5a623",
    accent_hover="#ffb43c",
    accent_pressed="#e09612",
    accent_soft="rgba(245, 166, 35, 0.16)",
    accent_text="#1c1c1e",
    danger="#d93025",
)

DARK = Tokens(
    name="dark",
    bg="#17181a",
    surface="#232427",
    surface_hover="#2c2d31",
    border="#35373b",
    text="#f2f2f4",
    text_secondary="#a3a4ab",
    text_muted="#6f7078",
    accent="#ffb02e",
    accent_hover="#ffc04f",
    accent_pressed="#e69a1c",
    accent_soft="rgba(255, 176, 46, 0.18)",
    accent_text="#1a1a1c",
    danger="#ff6b5e",
)

_QSS = Template(
    """
QMainWindow, QDialog { background: $bg; }
QLabel { color: $text; background: transparent; }
QLabel[role="secondary"] { color: $text_secondary; }
QLabel[role="muted"] { color: $text_muted; }
QLabel[role="title"] { font-size: 15pt; font-weight: 600; }
QLabel[role="section"] { color: $text_muted; font-size: 9pt; font-weight: 600; }
QLabel[role="cardTitle"] { color: $text; font-weight: 600; }
QLabel[role="badge"] {
    background: $accent_soft;
    color: $text_secondary;
    border-radius: 9px;
    padding: 1px 8px;
    font-size: 9pt;
}
QLabel[role="device-name"] { font-weight: 600; }
QLabel[role="device-sub"] { color: $text_secondary; font-size: 9pt; }
QLabel[role="row-name"] { color: $text_secondary; font-size: 10pt; }
QLabel[role="toast-text"] { color: $text; font-size: 10pt; }

QFrame#toast {
    background: $surface;
    border: 1px solid $border;
    border-radius: 10px;
}
QFrame#toast[kind="success"] { border-color: $accent; }

QFrame[role="divider"] { background: $border; border: none; max-height: 1px; }

QFrame[card="true"] {
    background: $surface;
    border: 1px solid $border;
    border-radius: 12px;
}

QPushButton {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 5px 14px;
    min-height: 22px;
}
QPushButton:hover { background: $surface_hover; }
QPushButton:pressed { background: $border; }
QPushButton:disabled { color: $text_muted; background: transparent; border-color: $border; }
QPushButton[variant="primary"] {
    background: $accent;
    color: $accent_text;
    border-color: $accent;
    font-weight: 600;
}
QPushButton[variant="primary"]:hover { background: $accent_hover; border-color: $accent_hover; }
QPushButton[variant="primary"]:pressed { background: $accent_pressed; border-color: $accent_pressed; }
QPushButton[variant="primary"]:disabled {
    background: $accent_soft;
    color: $text_muted;
    border-color: transparent;
}
QPushButton[variant="ghost"] { background: transparent; border-color: transparent; color: $text_secondary; }
QPushButton[variant="ghost"]:hover { background: $surface_hover; color: $text; }
QPushButton[variant="danger"] { color: $danger; }
QPushButton[danger="true"] { color: $danger; }
QPushButton[danger="true"]:disabled { color: $text_muted; }
QPushButton[accent="true"] { color: $accent; }
QPushButton[accent="true"]:hover { color: $accent_hover; }

QToolButton {
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 5px;
    color: $text_secondary;
}
QToolButton:hover { background: $surface_hover; color: $text; }
QToolButton:pressed { background: $border; }
QToolButton:checked { background: $accent_soft; color: $text; }
QToolButton::menu-indicator { image: none; width: 0; }
QToolButton#expander {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    border-radius: 10px;
    padding: 9px 12px;
    text-align: left;
}
QToolButton#expander:hover { background: $surface_hover; }
QToolButton#stepper-button { padding: 0; border: none; border-radius: 4px; }
QToolButton#stepper-button:hover { background: $surface_hover; }

QLineEdit, QAbstractSpinBox {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 4px 8px;
    min-height: 22px;
    selection-background-color: $accent;
    selection-color: $accent_text;
}
QComboBox {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 4px 26px 4px 8px;
    min-height: 22px;
    selection-background-color: $accent;
    selection-color: $accent_text;
}
QComboBox::drop-down { border: none; width: 26px; background: transparent; }
QComboBox::down-arrow { image: none; width: 0; height: 0; }
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox:focus { border-color: $accent; }
QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox:disabled {
    color: $text_muted;
    background: transparent;
}
QComboBox QAbstractItemView {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: $accent_soft;
    selection-color: $text;
    outline: 0;
}

QListWidget { background: transparent; border: none; outline: 0; }
QListWidget::item { color: $text; padding: 8px 10px; border-radius: 8px; margin: 1px 4px; }
QListWidget::item:hover { background: $surface_hover; }
QListWidget::item:selected { background: $accent_soft; color: $text; }
QListWidget#nav { padding: 12px 8px; background: transparent; }
QListWidget#nav::item { color: $text_secondary; padding: 9px 12px; margin: 1px 0; }
QListWidget#nav::item:selected { background: $accent_soft; color: $text; }

QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $border; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: $text_muted; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $border; border-radius: 4px; min-width: 28px; }
QScrollBar::handle:horizontal:hover { background: $text_muted; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }

QSlider::groove:horizontal { height: 4px; background: $border; border-radius: 2px; }
QSlider::sub-page:horizontal { background: $accent; border-radius: 2px; }
QSlider::handle:horizontal {
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 8px;
    background: $accent;
    border: 2px solid $surface;
}
QSlider::handle:horizontal:hover { background: $accent_hover; }
QSlider::handle:horizontal:pressed { background: $accent_pressed; }

QCheckBox { spacing: 8px; color: $text; }
QCheckBox:disabled { color: $text_muted; }

QMenuBar { background: $bg; color: $text; border: none; }
QMenuBar::item { padding: 5px 10px; background: transparent; border-radius: 6px; }
QMenuBar::item:selected { background: $surface_hover; }
QMenu { background: $surface; color: $text; border: 1px solid $border; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 6px 24px 6px 12px; border-radius: 6px; }
QMenu::item:selected { background: $accent_soft; color: $text; }
QMenu::separator { height: 1px; background: $border; margin: 5px 8px; }

QStatusBar { background: $surface; color: $text_secondary; border-top: 1px solid $border; }
QStatusBar::item { border: none; }
QStatusBar QLabel { color: $text_secondary; }

QSplitter::handle { background: $border; }
QSplitter::handle:horizontal { width: 1px; }

QProgressBar { background: $border; border: none; border-radius: 2px; height: 4px; }
QProgressBar::chunk { background: $accent; border-radius: 2px; }

QToolTip {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    padding: 4px 8px;
}

QMessageBox, QInputDialog { background: $bg; }
"""
)


def build_stylesheet(tokens: Tokens) -> str:
    return _QSS.substitute(asdict(tokens))


def build_palette(tokens: Tokens) -> QPalette:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(tokens.bg))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(tokens.text))
    palette.setColor(QPalette.ColorRole.Base, QColor(tokens.surface))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(tokens.surface_hover))
    palette.setColor(QPalette.ColorRole.Text, QColor(tokens.text))
    palette.setColor(QPalette.ColorRole.Button, QColor(tokens.surface))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(tokens.text))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(tokens.accent))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(tokens.accent_text))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(tokens.surface))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(tokens.text))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(tokens.text_muted))
    for role in (
        QPalette.ColorRole.Text,
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(tokens.text_muted))
    return palette


def detect_dark(app: QApplication) -> bool:
    scheme = app.styleHints().colorScheme()
    if scheme == Qt.ColorScheme.Dark:
        return True
    if scheme == Qt.ColorScheme.Light:
        return False
    return app.palette().color(QPalette.ColorRole.Window).lightness() < 128


_tokens: Tokens = LIGHT


def current_tokens() -> Tokens:
    return _tokens


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self, app: QApplication) -> None:
        super().__init__(app)
        self._app = app
        app.styleHints().colorSchemeChanged.connect(self._on_scheme_changed)

    def _on_scheme_changed(self, _scheme: Qt.ColorScheme) -> None:
        self.refresh()

    def refresh(self) -> None:
        global _tokens
        _tokens = DARK if detect_dark(self._app) else LIGHT
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
        font.setPointSizeF(10.5)
        self._app.setFont(font)
        self._app.setPalette(build_palette(_tokens))
        self._app.setStyleSheet(build_stylesheet(_tokens))
        self.changed.emit()


_manager: ThemeManager | None = None


def apply_theme(app: QApplication) -> ThemeManager:
    global _manager
    app.setStyle("Fusion")
    if _manager is None or _manager.parent() is not app:
        _manager = ThemeManager(app)
    _manager.refresh()
    return _manager


def manager() -> ThemeManager | None:
    return _manager
