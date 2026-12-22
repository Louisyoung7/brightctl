"""Tests for the pure helpers in packaging/build_deb.py."""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "build_deb", ROOT / "packaging" / "build_deb.py"
)
assert _SPEC is not None and _SPEC.loader is not None
build_deb = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(build_deb)


def test_read_version(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "demo"\nversion = "1.2.3"\n', encoding="utf-8"
    )
    assert build_deb.read_version(pyproject) == "1.2.3"


def test_read_version_missing(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "demo"\n', encoding="utf-8")
    with pytest.raises(ValueError):
        build_deb.read_version(pyproject)


def test_render_control() -> None:
    text = build_deb.render_control("0.6.0", "amd64", 42)
    assert "Package: brightctl" in text
    assert "Version: 0.6.0" in text
    assert "Architecture: amd64" in text
    assert "Installed-Size: 42" in text
    assert "Depends: ddcutil (>= 1.4)" in text
    assert "Description: DDC/CI external monitor control tool" in text
    # Debian control 续行必须以单个空格开头，且末尾有换行
    assert "\n Brightctl controls" in text
    assert "\n temperature and RGB gain" in text
    assert text.endswith("\n")


def test_render_scripts() -> None:
    assert build_deb.POSTINST.startswith("#!/bin/sh\n")
    assert "update-desktop-database" in build_deb.POSTINST
    assert "gtk-update-icon-cache" in build_deb.POSTINST
    assert build_deb.POSTRM.startswith("#!/bin/sh\n")
    assert "update-desktop-database" in build_deb.POSTRM


def test_sha256_file(tmp_path: Path) -> None:
    payload = tmp_path / "artifact.deb"
    payload.write_bytes(b"brightctl bytes")
    assert build_deb.sha256_file(payload) == hashlib.sha256(b"brightctl bytes").hexdigest()


def test_main_passes_version_override(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_build(root_dir: Path, version: str | None = None) -> Path:
        captured["version"] = version
        return Path("dist/fake.deb")

    monkeypatch.setattr(build_deb, "build", fake_build)
    assert build_deb.main(["1.2.3"]) == 0
    assert captured["version"] == "1.2.3"
