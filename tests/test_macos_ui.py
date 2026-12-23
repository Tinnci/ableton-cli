from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from ableton_cli import macos_ui
from ableton_cli.errors import AppError, ErrorCode


def _ok_proc(stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["osascript"], returncode=0, stdout=stdout, stderr="")


def _err_proc(stderr: str) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["osascript"], returncode=1, stdout="", stderr=stderr)


def test_save_live_set_ui_in_place_and_save_as(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    dest = tmp_path / "NewSet.als"

    def _fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if "Save Live Set As" in cmd[-1]:
            dest.write_bytes(b"als-data")
        return _ok_proc()

    monkeypatch.setattr(macos_ui.sys, "platform", "darwin")
    res_save = macos_ui.save_live_set_ui(runner=_fake_run)
    assert res_save == {"saved": True, "path": None, "via_ui": True, "mode": "save"}
    assert any("Save Live Set" in arg for arg in calls[-1])

    res_save_as = macos_ui.save_live_set_ui(path=dest, timeout_seconds=1.0, runner=_fake_run)
    assert res_save_as == {
        "saved": True,
        "path": str(dest.resolve()),
        "via_ui": True,
        "mode": "save_as",
    }


def test_collect_and_save_and_export_audio_ui(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wav_path = tmp_path / "mix.wav"

    def _fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if "Export Audio/Video" in cmd[-1]:
            wav_path.write_bytes(b"RIFFWAVE")
        return _ok_proc()

    monkeypatch.setattr(macos_ui.sys, "platform", "darwin")
    monkeypatch.setattr(macos_ui, "_STABILITY_POLL_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(macos_ui, "_STABILITY_WINDOW_SECONDS", 0.02)

    collected = macos_ui.collect_and_save_ui(runner=_fake_run)
    assert collected == {
        "saved": True,
        "collected": True,
        "via_ui": True,
        "mode": "collect_and_save",
    }

    exported = macos_ui.export_audio_ui(wav_path, timeout_seconds=2.0, runner=_fake_run)
    assert exported == {
        "exported": True,
        "path": str(wav_path.resolve()),
        "via_ui": True,
        "mode": "export_audio",
    }


def test_macos_ui_reports_accessibility_and_platform_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(macos_ui.sys, "platform", "linux")
    with pytest.raises(AppError) as non_mac:
        macos_ui.save_live_set_ui()
    assert non_mac.value.error_code == ErrorCode.INVALID_ARGUMENT

    monkeypatch.setattr(macos_ui.sys, "platform", "darwin")
    with pytest.raises(AppError) as denied:
        macos_ui.save_live_set_ui(
            runner=lambda *_a, **_kw: _err_proc(
                "osascript is not allowed assistive access. (-1719)"
            )
        )
    assert "Accessibility" in denied.value.hint


def test_open_live_set_detects_ableton_and_validates_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_file = tmp_path / "Song.als"
    set_file.write_bytes(b"als")
    launched: list[list[str]] = []

    monkeypatch.setattr(macos_ui.sys, "platform", "darwin")
    monkeypatch.setattr(
        macos_ui,
        "_detect_macos_ableton_app",
        lambda: Path("/Applications/Ableton Live 13 Beta.app"),
    )

    result = macos_ui.open_live_set(
        set_file,
        runner=lambda cmd, **_kw: (launched.append(cmd), _ok_proc())[1],
    )
    assert result["opened"] is True
    assert launched == [
        ["open", "-a", "/Applications/Ableton Live 13 Beta.app", str(set_file.resolve())]
    ]

    with pytest.raises(AppError) as missing:
        macos_ui.open_live_set(tmp_path / "Missing.als")
    assert missing.value.error_code == ErrorCode.INVALID_ARGUMENT


def test_song_ui_and_open_cli_commands(
    runner, cli_app, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ableton_cli.commands import song

    set_file = tmp_path / "Demo.als"
    set_file.write_bytes(b"als")
    wav_file = tmp_path / "Demo.wav"

    monkeypatch.setattr(
        song,
        "save_live_set_ui",
        lambda path=None: {
            "saved": True,
            "path": None if path is None else str(path),
            "via_ui": True,
            "mode": "save" if path is None else "save_as",
        },
    )
    monkeypatch.setattr(
        song,
        "collect_and_save_ui",
        lambda: {"saved": True, "collected": True, "via_ui": True, "mode": "collect_and_save"},
    )
    monkeypatch.setattr(
        song,
        "export_audio_ui",
        lambda path, timeout_seconds=180.0: {
            "exported": True,
            "path": str(path),
            "via_ui": True,
            "mode": "export_audio",
        },
    )
    monkeypatch.setattr(
        song,
        "open_live_set",
        lambda path, app_name=None: {"opened": True, "path": str(path), "app": app_name},
    )

    res_save = runner.invoke(cli_app, ["--output", "json", "song", "save", "--via-ui"])
    assert res_save.exit_code == 0, res_save.output
    assert json.loads(res_save.stdout)["result"]["mode"] == "save"

    res_collect = runner.invoke(cli_app, ["--output", "json", "song", "collect-and-save"])
    assert res_collect.exit_code == 0, res_collect.output
    assert json.loads(res_collect.stdout)["result"]["collected"] is True

    res_open = runner.invoke(cli_app, ["--output", "json", "song", "open", str(set_file)])
    assert res_open.exit_code == 0, res_open.output
    assert json.loads(res_open.stdout)["result"]["opened"] is True

    res_export = runner.invoke(
        cli_app,
        ["--output", "json", "song", "export", "audio", "--path", str(wav_file), "--via-ui"],
    )
    assert res_export.exit_code == 0, res_export.output
    assert json.loads(res_export.stdout)["result"]["exported"] is True

    res_ro = runner.invoke(cli_app, ["--read-only", "--output", "json", "song", "collect-and-save"])
    assert res_ro.exit_code != 0
    assert json.loads(res_ro.stdout)["error"]["code"] == "READ_ONLY_VIOLATION"
