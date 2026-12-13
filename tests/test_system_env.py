from __future__ import annotations

import os
import sys

from brightctl.system_env import system_env


def test_keeps_environment_without_frozen_bundle(monkeypatch) -> None:
    monkeypatch.setattr(sys, "_MEIPASS", None, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/usr/lib")

    assert system_env()["LD_LIBRARY_PATH"] == "/usr/lib"


def test_strips_bundle_library_path(monkeypatch, tmp_path) -> None:
    bundle = tmp_path / "_internal"
    bundle.mkdir()
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", os.pathsep.join([str(bundle), "/usr/lib"]))

    env = system_env({"LC_ALL": "C"})

    assert env["LD_LIBRARY_PATH"] == "/usr/lib"
    assert env["LC_ALL"] == "C"


def test_drops_library_path_that_only_contains_bundle(monkeypatch, tmp_path) -> None:
    bundle = tmp_path / "_internal"
    bundle.mkdir()
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", str(bundle))

    assert "LD_LIBRARY_PATH" not in system_env()
