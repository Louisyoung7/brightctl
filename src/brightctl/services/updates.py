from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import (
    QNetworkAccessManager,
    QNetworkProxy,
    QNetworkReply,
    QNetworkRequest,
)

GITHUB_OWNER = "Louisyoung7"
GITHUB_REPO = "brightctl"
# releases.atom 不消耗 GitHub API 的每小时 60 次匿名额度。
FEED_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases.atom"


@dataclass(frozen=True)
class Release:
    version: str
    title: str
    url: str


def parse_version(text: str) -> tuple[int, ...] | None:
    value = text.strip()
    if value[:1] in ("v", "V"):
        value = value[1:]
    value = value.split("-", 1)[0]
    if not value:
        return None
    parts = value.split(".")
    numbers: list[int] = []
    for part in parts:
        if not part.isdigit():
            return None
        numbers.append(int(part))
    return tuple(numbers)


def is_newer(candidate: str, current: str) -> bool:
    lhs = parse_version(candidate)
    rhs = parse_version(current)
    if lhs is None or rhs is None:
        return False
    width = max(len(lhs), len(rhs))
    padded_lhs = lhs + (0,) * (width - len(lhs))
    padded_rhs = rhs + (0,) * (width - len(rhs))
    return padded_lhs > padded_rhs


def parse_atom_feed(data: bytes) -> Release | None:
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None

    entry = root.find("{*}entry")
    if entry is None:
        return None

    title = (entry.findtext("{*}title") or "").strip()
    url = ""
    for link in entry.findall("{*}link"):
        if link.get("rel", "alternate") == "alternate" and link.get("href"):
            url = link.get("href", "")
            break

    version = title.lstrip("vV")
    if parse_version(version) is None and url:
        version = url.rstrip("/").rsplit("/", 1)[-1].lstrip("vV")
    if parse_version(version) is None:
        return None
    return Release(version=version, title=title or version, url=url)


class UpdateChecker(QObject):
    update_available = Signal(str, str)
    up_to_date = Signal(str)
    check_failed = Signal(str)

    def __init__(self, current_version: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._current = current_version
        self._manager = QNetworkAccessManager(self)
        self._reply: QNetworkReply | None = None

    def set_proxy(self, proxy: QNetworkProxy) -> None:
        self._manager.setProxy(proxy)

    def check(self) -> None:
        if self._reply is not None:
            return
        request = QNetworkRequest(QUrl(FEED_URL))
        request.setHeader(
            QNetworkRequest.KnownHeaders.UserAgentHeader, f"brightctl/{self._current}"
        )
        request.setRawHeader(b"Accept", b"application/atom+xml")
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        request.setTransferTimeout(15000)
        self._reply = self._manager.get(request)
        self._reply.finished.connect(self._on_finished)

    def _on_finished(self) -> None:
        reply, self._reply = self._reply, None
        if reply is None:
            return
        error = reply.error()
        error_text = reply.errorString()
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        # 失败的 QNetworkReply 设备已关闭，读它会触发 QIODevice::read 警告。
        payload = reply.readAll().data() if error == QNetworkReply.NetworkError.NoError else b""
        reply.deleteLater()

        if error != QNetworkReply.NetworkError.NoError:
            if status == 404:
                self.check_failed.emit("上游还没有发布过版本。")
            else:
                self.check_failed.emit(f"检查更新失败：{error_text}")
            return

        release = parse_atom_feed(payload)
        if release is None:
            self.check_failed.emit("无法解析更新信息。")
            return

        if is_newer(release.version, self._current):
            self.update_available.emit(release.version, release.url)
        else:
            self.up_to_date.emit(release.version)
