from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

from remote_script.AbletonCliRemote.command_backend import CommandError, dispatch_command
from remote_script.AbletonCliRemote.live_backend import LiveBackend


class _CuePoint:
    def __init__(self, time: float, name: str = "") -> None:
        self.time = float(time)
        self.name = name
        self.jumped = False

    def jump(self) -> None:
        self.jumped = True


class _SongStub:
    def __init__(self) -> None:
        self.tempo = 120.0
        self.is_playing = False
        self.current_song_time = 0.0
        self.signature_numerator = 4
        self.signature_denominator = 4
        self.metronome = False
        self.loop = False
        self.loop_start = 0.0
        self.loop_length = 16.0
        self.can_undo = True
        self.can_redo = True
        self.undo_calls = 0
        self.redo_calls = 0
        self.cue_points: list[_CuePoint] = []
        self.tracks: list[Any] = []
        self.return_tracks: list[Any] = []
        self.scenes: list[Any] = []
        self.master_track = SimpleNamespace(
            name="Master",
            devices=[],
            mixer_device=SimpleNamespace(
                volume=SimpleNamespace(value=0.85),
                panning=SimpleNamespace(value=0.0),
            ),
        )

    def undo(self) -> None:
        self.undo_calls += 1

    def redo(self) -> None:
        self.redo_calls += 1

    def set_or_delete_cue(self) -> None:
        for index, cue in enumerate(self.cue_points):
            if abs(cue.time - self.current_song_time) < 1e-6:
                self.cue_points.pop(index)
                return
        self.cue_points.append(_CuePoint(self.current_song_time, str(len(self.cue_points) + 1)))
        self.cue_points.sort(key=lambda item: item.time)


class _SurfaceStub:
    def __init__(self) -> None:
        self._song = _SongStub()
        self._app = SimpleNamespace()

    def song(self) -> _SongStub:
        return self._song

    def application(self) -> Any:
        return self._app


def test_song_undo_and_redo_use_live_song_api() -> None:
    surface = _SurfaceStub()
    backend = LiveBackend(surface)

    assert backend.song_undo() == {"undone": True}
    assert surface.song().undo_calls == 1
    assert backend.song_redo() == {"redone": True}
    assert surface.song().redo_calls == 1

    surface.song().can_undo = False
    surface.song().can_redo = False
    assert backend.song_undo() == {"undone": False}
    assert backend.song_redo() == {"redone": False}
    assert surface.song().undo_calls == 1
    assert surface.song().redo_calls == 1


def test_transport_metronome_loop_and_signature_backend_and_dispatch() -> None:
    surface = _SurfaceStub()
    backend = LiveBackend(surface)

    assert dispatch_command(backend, "transport_metronome_get", {}) == {"metronome": False}
    assert dispatch_command(backend, "transport_metronome_set", {"value": True}) == {
        "metronome": True
    }
    assert surface.song().metronome is True

    loop_after = dispatch_command(
        backend,
        "transport_loop_set",
        {"enabled": True, "start": 32.0, "length": 16.0},
    )
    assert loop_after == {"enabled": True, "start": 32.0, "length": 16.0}
    assert dispatch_command(backend, "transport_loop_get", {}) == loop_after

    sig_after = dispatch_command(
        backend,
        "transport_signature_set",
        {"numerator": 6, "denominator": 8},
    )
    assert sig_after == {"numerator": 6, "denominator": 8}
    assert dispatch_command(backend, "transport_signature_get", {}) == sig_after

    for command, args in (
        ("transport_loop_set", {}),
        ("transport_loop_set", {"start": -1.0}),
        ("transport_loop_set", {"length": 0.0}),
        ("transport_signature_set", {"numerator": 0, "denominator": 4}),
        ("transport_signature_set", {"numerator": 4, "denominator": 3}),
    ):
        with pytest.raises(CommandError) as exc_info:
            dispatch_command(backend, command, args)
        assert exc_info.value.code == "INVALID_ARGUMENT"


def test_arrangement_locators_add_list_jump_and_delete() -> None:
    surface = _SurfaceStub()
    surface.song().current_song_time = 12.0
    backend = LiveBackend(surface)

    added = dispatch_command(
        backend, "arrangement_locator_add", {"time": 32.0, "name": "Interlude"}
    )
    assert added == {"index": 0, "name": "Interlude", "time": 32.0, "created": True}
    assert surface.song().current_song_time == 12.0

    listed = dispatch_command(backend, "arrangement_locator_list", {})
    assert listed == {"locators": [{"index": 0, "name": "Interlude", "time": 32.0}]}

    with pytest.raises(CommandError) as dup_exc:
        dispatch_command(backend, "arrangement_locator_add", {"time": 32.0, "name": "Dup"})
    assert dup_exc.value.code == "INVALID_ARGUMENT"

    jumped = dispatch_command(backend, "arrangement_locator_jump", {"name": "Interlude"})
    assert jumped == {"index": 0, "name": "Interlude", "time": 32.0, "jumped": True}
    assert surface.song().cue_points[0].jumped is True

    deleted = dispatch_command(backend, "arrangement_locator_delete", {"index": 0})
    assert deleted == {"index": 0, "name": "Interlude", "time": 32.0, "deleted": True}
    assert dispatch_command(backend, "arrangement_locator_list", {}) == {"locators": []}


class _FakeTransportAndLocatorClient:
    def transport_metronome_get(self) -> dict[str, object]:
        return {"metronome": True}

    def transport_metronome_set(self, value: bool) -> dict[str, object]:
        return {"metronome": value}

    def transport_loop_get(self) -> dict[str, object]:
        return {"enabled": True, "start": 16.0, "length": 32.0}

    def transport_loop_set(
        self,
        *,
        enabled: bool | None = None,
        start: float | None = None,
        length: float | None = None,
    ) -> dict[str, object]:
        return {
            "enabled": bool(enabled),
            "start": 0.0 if start is None else start,
            "length": 16.0 if length is None else length,
        }

    def transport_signature_get(self) -> dict[str, object]:
        return {"numerator": 4, "denominator": 4}

    def transport_signature_set(self, numerator: int, denominator: int) -> dict[str, object]:
        return {"numerator": numerator, "denominator": denominator}

    def arrangement_locator_list(self) -> dict[str, object]:
        return {"locators": [{"index": 0, "name": "Chorus", "time": 64.0}]}

    def arrangement_locator_add(self, time: float, name: str | None = None) -> dict[str, object]:
        return {"index": 0, "name": name or "1", "time": time, "created": True}

    def arrangement_locator_jump(
        self, *, index: int | None = None, name: str | None = None
    ) -> dict[str, object]:
        return {"index": index or 0, "name": name or "Chorus", "time": 64.0, "jumped": True}

    def arrangement_locator_delete(
        self, *, index: int | None = None, name: str | None = None
    ) -> dict[str, object]:
        return {"index": index or 0, "name": name or "Chorus", "time": 64.0, "deleted": True}


def test_transport_controls_and_locator_cli(runner, cli_app, monkeypatch) -> None:
    from ableton_cli.commands import arrangement, transport

    fake = _FakeTransportAndLocatorClient()
    monkeypatch.setattr(transport, "get_client", lambda ctx: fake)
    monkeypatch.setattr(arrangement, "get_client", lambda ctx: fake)

    for argv, expected_key, expected_val in (
        (["--output", "json", "transport", "metronome", "get"], "metronome", True),
        (["--output", "json", "transport", "metronome", "set", "false"], "metronome", False),
        (["--output", "json", "transport", "loop", "get"], "start", 16.0),
        (
            [
                "--output",
                "json",
                "transport",
                "loop",
                "set",
                "--enabled",
                "--start",
                "32",
                "--length",
                "16",
            ],
            "length",
            16.0,
        ),
        (["--output", "json", "transport", "signature", "get"], "numerator", 4),
        (["--output", "json", "transport", "signature", "set", "3", "4"], "numerator", 3),
        (
            ["--output", "json", "arrangement", "locator", "list"],
            "locators",
            [{"index": 0, "name": "Chorus", "time": 64.0}],
        ),
        (
            ["--output", "json", "arrangement", "locator", "add", "64", "--name", "Chorus"],
            "created",
            True,
        ),
        (
            ["--output", "json", "arrangement", "locator", "jump", "--name", "Chorus"],
            "jumped",
            True,
        ),
        (
            ["--output", "json", "arrangement", "locator", "delete", "--index", "0"],
            "deleted",
            True,
        ),
    ):
        res = runner.invoke(cli_app, argv)
        assert res.exit_code == 0, res.output
        assert json.loads(res.stdout)["result"][expected_key] == expected_val
