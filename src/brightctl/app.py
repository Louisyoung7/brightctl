import sys

from brightctl import cli


def main() -> int:
    raw_args = sys.argv[1:]
    args = [arg for arg in raw_args if arg != "--silent"]
    silent = len(args) != len(raw_args)
    if args and (args[0] in cli.COMMANDS or args[0] in ("-h", "--help", "-V", "--version")):
        return cli.run(args)

    import signal

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from .backends.ddcutil_cli import DdcutilCLI
    from .services.settings import (
        PerformanceOptions,
        load_control_options,
        load_performance_mode,
        sleep_multiplier_for,
    )
    from .ui.main_window import MainWindow
    from .ui.theme import apply_theme
    from .ui.tray_icon import make_app_icon

    app = QApplication([sys.argv[0], *args])
    app.setApplicationName("brightctl")
    app.setApplicationDisplayName("Brightctl")
    app.setOrganizationName("brightctl")
    apply_theme(app)
    app.setWindowIcon(make_app_icon())

    def quit_on_sigint(*_args: object) -> None:
        app.quit()

    signal.signal(signal.SIGINT, quit_on_sigint)
    # Qt 的 C++ 事件循环期间 Python 信号处理器不会执行，空定时器让解释器定期检查 SIGINT
    heartbeat = QTimer()
    heartbeat.setInterval(200)
    heartbeat.timeout.connect(lambda: None)
    heartbeat.start()

    performance = PerformanceOptions(
        sleep_multiplier=sleep_multiplier_for(load_performance_mode())
    )
    controls = load_control_options()
    window = MainWindow(
        DdcutilCLI(performance=performance),
        performance=performance,
        controls=controls,
    )
    # 静默启动时仅驻留托盘；托盘不可用时仍显示窗口，避免程序完全隐身
    if not silent or not window.tray_available:
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
