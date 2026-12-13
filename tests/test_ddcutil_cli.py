import subprocess

import pytest

import brightctl.backends.ddcutil_cli as ddcutil_cli_module
from brightctl.backends.ddcutil_cli import DdcutilCLI, DdcutilError
from brightctl.models.displays import Display
from brightctl.services.settings import PerformanceOptions

DISPLAY = Display(
    number=1,
    bus=15,
    connector="card2-DP-3",
    manufacturer="LHC",
    model="P2510H PLUS",
    serial="0000000000000",
)


def _capture(monkeypatch, returncodes: list[int] | None = None) -> list[list[str]]:
    calls: list[list[str]] = []
    codes = list(returncodes or [])

    def fake_run(cmd, **_kwargs):
        calls.append(cmd)
        returncode = codes.pop(0) if codes else 0
        return subprocess.CompletedProcess(cmd, returncode, "", "boom" if returncode else "")

    monkeypatch.setattr(ddcutil_cli_module.subprocess, "run", fake_run)
    return calls


def test_performance_flags_are_prepended(monkeypatch) -> None:
    calls = _capture(monkeypatch)
    DdcutilCLI(performance=PerformanceOptions(0.5)).detect()

    assert calls[0][:3] == ["ddcutil", "--sleep-multiplier=0.5", "--lazy-sleep"]


def test_compat_mode_adds_no_flags(monkeypatch) -> None:
    calls = _capture(monkeypatch)
    DdcutilCLI(performance=PerformanceOptions(1.0)).detect()

    assert calls[0][:2] == ["ddcutil", "detect"]
    assert "--lazy-sleep" not in calls[0]


def test_write_vcps_batches_into_single_call(monkeypatch) -> None:
    calls = _capture(monkeypatch)
    DdcutilCLI(performance=PerformanceOptions(1.0)).write_vcps(DISPLAY, {0x10: 42, 0x12: 30})

    assert calls == [["ddcutil", "--bus", "15", "setvcp", "10", "42", "12", "30", "--noverify"]]


def test_write_vcps_falls_back_to_report_failures(monkeypatch) -> None:
    calls = _capture(monkeypatch, returncodes=[1, 0, 1])

    with pytest.raises(DdcutilError) as excinfo:
        DdcutilCLI(performance=PerformanceOptions(1.0)).write_vcps(
            DISPLAY, {0x10: 42, 0x12: 30}
        )

    assert len(calls) == 3
    assert "0x12" in str(excinfo.value)


def test_write_vcps_ignores_empty_values(monkeypatch) -> None:
    calls = _capture(monkeypatch)
    DdcutilCLI().write_vcps(DISPLAY, {})

    assert calls == []
