from __future__ import annotations

import hashlib
import platform
import shutil
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    QProcess,
    QProcessEnvironment,
    QUrl,
    Signal,
)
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


def release_tag(url: str) -> str:
    marker = "/releases/tag/"
    index = url.find(marker)
    if index < 0:
        return ""
    return url[index + len(marker) :].strip("/")


def deb_architecture(machine: str | None = None) -> str:
    name = (machine if machine is not None else platform.machine()).lower()
    aliases = {
        "x86_64": "amd64",
        "amd64": "amd64",
        "aarch64": "arm64",
        "arm64": "arm64",
        "armv7l": "armhf",
        "i386": "i386",
        "i686": "i386",
    }
    return aliases.get(name, name)


def deb_asset_url(tag: str, version: str, arch: str) -> str:
    return (
        f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases/download/"
        f"{tag}/{GITHUB_REPO}_{version}_{arch}.deb"
    )


def checksums_url(tag: str) -> str:
    return (
        f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases/download/"
        f"{tag}/checksums.sha256"
    )


def checksum_for(text: str, filename: str) -> str | None:
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 2 or parts[-1].lstrip("*") != filename:
            continue
        value = parts[0].lower()
        if len(value) == 64 and all(char in "0123456789abcdef" for char in value):
            return value
    return None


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


class UpdateInstaller(QObject):
    download_progress = Signal(int, int)
    installing = Signal()
    finished = Signal(bool, str)
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._manager = QNetworkAccessManager(self)
        self._reply: QNetworkReply | None = None
        self._process: QProcess | None = None
        self._file = None
        self._path: Path | None = None
        self._asset_name = ""
        self._checksums_url = ""
        self._cancelled = False
        self._installing = False

    def set_proxy(self, proxy: QNetworkProxy) -> None:
        self._manager.setProxy(proxy)

    def install(self, release: Release) -> None:
        if self._reply is not None or self._installing:
            return

        tag = release_tag(release.url)
        if not tag:
            self.failed.emit("无法从发布信息中确定更新包地址，请打开发布页手动下载。")
            return

        arch = deb_architecture()
        self._asset_name = f"{GITHUB_REPO}_{release.version}_{arch}.deb"
        self._checksums_url = checksums_url(tag)
        self._cancelled = False
        try:
            self._path = _download_dir() / self._asset_name
            self._file = self._path.open("wb")
            # apt 安装本地 deb 时会用 _apt 用户读取文件，需保证可读
            self._path.chmod(0o644)
        except OSError as exc:
            self._file = None
            self._path = None
            self.failed.emit(f"无法写入更新包：{exc}")
            return

        request = QNetworkRequest(
            QUrl(deb_asset_url(tag, release.version, arch))
        )
        request.setHeader(
            QNetworkRequest.KnownHeaders.UserAgentHeader, f"brightctl/{release.version}"
        )
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        request.setTransferTimeout(300000)

        self._reply = self._manager.get(request)
        self._reply.readyRead.connect(self._on_ready_read)
        self._reply.downloadProgress.connect(
            lambda received, total: self.download_progress.emit(
                int(received), int(total)
            )
        )
        self._reply.finished.connect(self._on_download_finished)

    def cancel(self) -> None:
        if self._installing:
            return
        self._cancelled = True
        if self._reply is not None:
            self._reply.abort()
        self._remove_download()

    def _on_ready_read(self) -> None:
        reply = self._reply
        if reply is None or self._file is None:
            return
        self._file.write(bytes(reply.readAll().data()))

    def _on_download_finished(self) -> None:
        reply, self._reply = self._reply, None
        if reply is None:
            return

        error = reply.error()
        error_text = reply.errorString()
        status = reply.attribute(
            QNetworkRequest.Attribute.HttpStatusCodeAttribute
        )
        if error == QNetworkReply.NetworkError.NoError and self._file is not None:
            self._file.write(bytes(reply.readAll().data()))
        if self._file is not None:
            self._file.close()
            self._file = None
        reply.deleteLater()

        if self._cancelled:
            self._remove_download()
            return

        if error != QNetworkReply.NetworkError.NoError:
            self._remove_download()
            if status == 404:
                self.failed.emit(
                    "该版本没有提供匹配当前架构的安装包，请打开发布页手动下载。"
                )
            else:
                self.failed.emit(f"下载更新包失败：{error_text}")
            return

        if self._path is None or not self._path.is_file() or self._path.stat().st_size == 0:
            self._remove_download()
            self.failed.emit("下载的更新包为空。")
            return

        self._fetch_checksum()

    def _fetch_checksum(self) -> None:
        request = QNetworkRequest(QUrl(self._checksums_url))
        request.setHeader(
            QNetworkRequest.KnownHeaders.UserAgentHeader, "brightctl"
        )
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        request.setTransferTimeout(30000)
        self._reply = self._manager.get(request)
        self._reply.finished.connect(self._on_checksum_finished)

    def _on_checksum_finished(self) -> None:
        reply, self._reply = self._reply, None
        if reply is None:
            return

        error = reply.error()
        error_text = reply.errorString()
        payload = (
            bytes(reply.readAll().data())
            if error == QNetworkReply.NetworkError.NoError
            else b""
        )
        reply.deleteLater()

        if self._cancelled:
            self._remove_download()
            return

        if error != QNetworkReply.NetworkError.NoError:
            self._remove_download()
            self.failed.emit(f"下载校验文件失败：{error_text}")
            return

        expected = checksum_for(
            payload.decode("utf-8", "replace"), self._asset_name
        )
        if expected is None or self._path is None:
            self._remove_download()
            self.failed.emit("校验文件中没有找到更新包摘要，已取消安装。")
            return

        digest = hashlib.sha256()
        with self._path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
        if digest.hexdigest() != expected:
            self._remove_download()
            self.failed.emit("更新包校验失败，已删除下载文件。")
            return

        self._start_install()

    def _start_install(self) -> None:
        pkexec = shutil.which("pkexec")
        path_hint = self._path
        if pkexec is None or path_hint is None:
            self.failed.emit(
                "未找到 pkexec，无法弹出授权窗口。\n"
                f"请手动安装下载好的包：{path_hint}"
            )
            return

        self._installing = True
        self.installing.emit()

        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("DEBIAN_FRONTEND", "noninteractive")
        environment.insert("APT_LISTCHANGES_FRONTEND", "none")

        self._process = QProcess(self)
        self._process.setProcessEnvironment(environment)
        self._process.setProgram(pkexec)
        # pkexec 会清掉大部分环境变量，用 env 显式带上非交互设置
        self._process.setArguments(
            [
                "env",
                "DEBIAN_FRONTEND=noninteractive",
                "APT_LISTCHANGES_FRONTEND=none",
                "apt-get",
                "install",
                "-y",
                str(path_hint),
            ]
        )
        self._process.errorOccurred.connect(self._on_process_error)
        self._process.finished.connect(self._on_process_finished)
        self._process.start()

    def _on_process_error(self, error: QProcess.ProcessError) -> None:
        if error != QProcess.ProcessError.FailedToStart:
            return
        process, self._process = self._process, None
        message = process.errorString() if process is not None else ""
        if process is not None:
            process.deleteLater()
        self._installing = False
        path_hint = self._path
        self.failed.emit(
            f"无法启动安装程序：{message}\n"
            f"可手动安装：sudo apt install {path_hint}"
        )

    def _on_process_finished(
        self, exit_code: int, status: QProcess.ExitStatus
    ) -> None:
        process, self._process = self._process, None
        output = b""
        if process is not None:
            output = bytes(process.readAllStandardError().data()) + bytes(
                process.readAllStandardOutput().data()
            )
            process.deleteLater()
        self._installing = False

        if status == QProcess.ExitStatus.NormalExit and exit_code == 0:
            self._remove_download()
            self.finished.emit(True, "新版本已安装，重启 Brightctl 后生效。")
            return

        detail = output.decode("utf-8", "replace").strip()
        if not detail and exit_code in (126, 127):
            detail = "授权被取消或未通过。"
        path_hint = self._path
        if not detail:
            detail = f"安装失败（退出码 {exit_code}）。"
        detail += f"\n可手动安装：sudo apt install {path_hint}"
        self.finished.emit(False, detail)

    def _remove_download(self) -> None:
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                pass
            self._file = None
        if self._path is not None:
            try:
                self._path.unlink()
            except OSError:
                pass
            self._path = None


def _download_dir() -> Path:
    # 放在系统临时目录：家目录通常为 700，_apt 用户无法读取其中的 deb
    directory = Path(tempfile.gettempdir()) / "brightctl-updates"
    directory.mkdir(mode=0o755, exist_ok=True)
    directory.chmod(0o755)
    return directory
