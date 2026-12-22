#!/usr/bin/env python3
"""Build a self-contained Ubuntu .deb for brightctl.

Replaces the old packaging/build_deb.sh. Pure helpers (version parsing,
control rendering, checksum generation) are kept separate from the
side-effecting build steps so they can be unit-tested without PyInstaller
or dpkg-deb.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib  # type: ignore[no-redef]

MAINTAINER = "Louisyoung7 <Louisyoung7@users.noreply.github.com>"
DEPENDS = (
    "ddcutil (>= 1.4), libxcb1, libxcb-icccm4, libxcb-image0, "
    "libxcb-keysyms1, libxcb-render-util0, libxcb-shape0, libxcb-xfixes0, "
    "libxkbcommon-x11-0, libegl1, libgl1, libfontconfig1, libdbus-1-3, "
    "libudev1, libssl3"
)
DESCRIPTION_SHORT = "DDC/CI external monitor control tool"
DESCRIPTION_LONG = (
    "Brightctl controls brightness, contrast, volume, input source, color",
    "temperature and RGB gain of external monitors over DDC/CI. It ships",
    "both a Qt graphical interface and a command line mode.",
)

POSTINST = """#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t /usr/share/icons/hicolor 2>/dev/null || true
fi
exit 0
"""

POSTRM = """#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
exit 0
"""


def read_version(pyproject: Path) -> str:
    """Read [project].version from pyproject.toml using a real TOML parser."""
    with pyproject.open("rb") as stream:
        data = tomllib.load(stream)
    version = data.get("project", {}).get("version")
    if not isinstance(version, str) or not version:
        raise ValueError(f"{pyproject} 中找不到 project.version")
    return version


def detect_architecture() -> str:
    result = subprocess.run(
        ["dpkg", "--print-architecture"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def installed_size_kib(root: Path) -> int:
    """Same semantics as ``du -sk --exclude=DEBIAN`` used by the old script."""
    result = subprocess.run(
        ["du", "-sk", "--exclude=DEBIAN", str(root)],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(result.stdout.split()[0])


def render_control(version: str, arch: str, size_kib: int) -> str:
    lines = [
        "Package: brightctl",
        f"Version: {version}",
        "Section: utils",
        "Priority: optional",
        f"Architecture: {arch}",
        f"Maintainer: {MAINTAINER}",
        f"Installed-Size: {size_kib}",
        f"Depends: {DEPENDS}",
        f"Description: {DESCRIPTION_SHORT}",
    ]
    lines.extend(f" {line}" for line in DESCRIPTION_LONG)
    return "\n".join(lines) + "\n"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _install(source: Path, target: Path) -> None:
    shutil.copyfile(source, target)
    target.chmod(0o644)


def build(root_dir: Path, version: str | None = None) -> Path:
    """Run PyInstaller, assemble the deb tree and return the .deb path."""
    version = version or read_version(root_dir / "pyproject.toml")
    arch = detect_architecture()
    dist_dir = root_dir / "dist"
    root = root_dir / "build" / "deb" / f"root-{arch}"

    if importlib.util.find_spec("PyInstaller") is None:
        raise SystemExit("缺少 pyinstaller，请先安装：pip install -e '.[packaging]'")

    if root.exists():
        shutil.rmtree(root)
    for subdir in (
        "DEBIAN",
        "opt",
        "usr/bin",
        "usr/share/applications",
        "usr/share/icons/hicolor/scalable/apps",
        "usr/share/doc/brightctl",
    ):
        (root / subdir).mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--name",
            "brightctl",
            "--paths",
            str(root_dir / "src"),
            "--specpath",
            str(root_dir / "build"),
            "--workpath",
            str(root_dir / "build" / "pyinstaller"),
            "--distpath",
            str(root / "opt"),
            str(root_dir / "packaging" / "launcher.py"),
        ],
        check=True,
        cwd=root_dir,
    )

    (root / "usr/bin/brightctl").symlink_to("/opt/brightctl/brightctl")
    _install(
        root_dir / "packaging/brightctl.desktop",
        root / "usr/share/applications/brightctl.desktop",
    )
    _install(
        root_dir / "packaging/brightctl.svg",
        root / "usr/share/icons/hicolor/scalable/apps/brightctl.svg",
    )
    _install(root_dir / "LICENSE", root / "usr/share/doc/brightctl/copyright")

    control = root / "DEBIAN/control"
    control.write_text(
        render_control(version, arch, installed_size_kib(root)), encoding="utf-8"
    )
    for name, content in (("postinst", POSTINST), ("postrm", POSTRM)):
        script = root / "DEBIAN" / name
        script.write_text(content, encoding="utf-8")
        script.chmod(0o755)

    dist_dir.mkdir(parents=True, exist_ok=True)
    deb = dist_dir / f"brightctl_{version}_{arch}.deb"
    deb.unlink(missing_ok=True)
    subprocess.run(
        ["dpkg-deb", "--build", "--root-owner-group", str(root), str(deb)],
        check=True,
        stdout=subprocess.DEVNULL,
    )

    checksums = dist_dir / "checksums.sha256"
    checksums.write_text(f"{sha256_file(deb)}  {deb.name}\n", encoding="utf-8")
    return deb


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="构建 brightctl 的 Ubuntu deb 安装包"
    )
    parser.add_argument(
        "version",
        nargs="?",
        help="覆盖版本号（默认从 pyproject.toml 读取）",
    )
    args = parser.parse_args(argv)
    root_dir = Path(__file__).resolve().parent.parent
    deb = build(root_dir, args.version)
    print(f"deb: {deb}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
