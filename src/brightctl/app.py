from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .backends.ddcutil_cli import DdcutilCLI
from .ui.main_window import MainWindow
from .ui.tray_icon import make_app_icon


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("brightctl")
    app.setApplicationDisplayName("Brightctl")
    app.setOrganizationName("brightctl")
    app.setWindowIcon(make_app_icon())

    window = MainWindow(DdcutilCLI())
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
