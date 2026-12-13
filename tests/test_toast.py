from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from brightctl.ui.toast import Toast


def test_toast_presents_and_autohides(qapp) -> None:
    parent = QWidget()
    parent.resize(400, 300)
    parent.show()

    toast = Toast(parent, "VCP 0x10 已更新", "success", duration=60)
    toast.present()

    assert toast.isVisible()
    QTest.qWait(700)
    assert not toast.isVisible()
    parent.close()
