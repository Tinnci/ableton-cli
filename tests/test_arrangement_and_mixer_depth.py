from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

from remote_script.AbletonCliRemote.command_backend import CommandError, dispatch_command
from remote_script.AbletonCliRemote.live_backend import LiveBackend


class _Param:
    def __init__(self, value: float, minimum: float = 0.0, maximum: float = 1.0) -> None:
        self.value = float(value)
        self.min = float(minimum)
        self.max = float(maximum)


class _ArrClip:
    def __init__(
        self,
        *,
        name: str,
        start_time: float,
        length: float = 8.0,
        is_audio: bool = True,
    ) -> None:
        self.name = name
        self.start_time = float(start_time)
        self.length = float(length)
        self.is_audio_clip = is_audio
        self.is_midi_clip = not is_audio
        self.muted = False
        self.warp_markers: list[Any] = [SimpleNamespace(beat_time=0.0, sample_time=0.0)]

    def add_warp_marker(self, marker: dict[str, float]) -> None:
        self.warp_markers.append(
            SimpleNamespace(
                beat_time=float(marker["beat_time"]),
                sample_time=float(marker.get("sample_time", 0.0)),
            )
        )

    def move_warp_marker(self, beat_time: float, distance: float) -> None:
        for marker in self.warp_markers:
            if abs(marker.beat_time - beat_time) < 1e-6:
                marker.beat_time = beat_time + distance
                return

    def remove_warp_marker(self, beat_time: float) -> None:
        self.warp_markers = [
            marker for marker in self.warp_markers if abs(marker.beat_time - beat_time) >= 1e-6
        ]


class _DrumChain:
    def __init__(self, name: str, in_note: int, choke_group: int = 0) -> None:
        self.name = name
        self.in_note = in_note
        self.choke_group = choke_group
        self.mute = False
        self.solo = False
        self.devices: list[Any] = []
        self.mixer_device = SimpleNamespace(
            volume=_Param(0.85, 0.0, 1.0),
            panning=_Param(0.0, -1.0, 1.0),
            sends=[_Param(0.0, 0.0, 1.0), _Param(0.2, 0.0, 1.0)],
        )


class _Track:
    def __init__(
        self, name: str, *, is_audio: bool = True, devices: list[Any] | None = None
    ) -> None:
        self.name = name
        self.has_audio_input = is_audio
        self.has_midi_input = not is_audio
        self.mute = False
        self.solo = False
        self.arm = False
        self.devices = list(devices or [])
        self.clip_slots: list[Any] = []
        self.arrangement_clips: list[_ArrClip] = []
        self.mixer_device = SimpleNamespace(
            volume=_Param(0.75, 0.0, 1.0),
            panning=_Param(-0.1, -1.0, 1.0),
            sends=[_Param(0.25, 0.0, 1.0)],
        )

    def duplicate_clip_to_arrangement(self, clip: _ArrClip, destination_time: float) -> None:
        copy = _ArrClip(
            name=clip.name,
            start_time=destination_time,
            length=clip.length,
            is_audio=clip.is_audio_clip,
        )
        self.arrangement_clips.append(copy)
        self.arrangement_clips.sort(key=lambda item: item.start_time)


def _backend_stub() -> tuple[LiveBackend, Any]:
    hat = _DrumChain("Closed Hat", in_note=42, choke_group=0)
    open_hat = _DrumChain("Open Hat", in_note=46, choke_group=0)
    drum_rack = SimpleNamespace(
        name="Jazzy Kit",
        class_name="DrumGroupDevice",
        can_have_chains=True,
        chains=[hat, open_hat],
        parameters=[],
    )
    vocal_track = _Track("Vocals", is_audio=True)
    vocal_track.arrangement_clips.append(_ArrClip(name="Verse 1", start_time=16.0, is_audio=True))
    drums_track = _Track("Drums", is_audio=False, devices=[drum_rack])
    ret_reverb = SimpleNamespace(
        name="A-Reverb",
        mute=False,
        solo=False,
        devices=[SimpleNamespace(name="Reverb", class_name="Reverb")],
        mixer_device=SimpleNamespace(
            volume=_Param(0.8, 0.0, 1.0),
            panning=_Param(0.0, -1.0, 1.0),
        ),
    )
    master = SimpleNamespace(
        name="Master",
        devices=[SimpleNamespace(name="Limiter", class_name="Limiter")],
        mixer_device=SimpleNamespace(
            volume=_Param(0.85, 0.0, 1.0),
            panning=_Param(0.0, -1.0, 1.0),
            crossfader=_Param(0.0, -1.0, 1.0),
            cue_volume=_Param(0.5, 0.0, 1.0),
        ),
    )
    song = SimpleNamespace(
        tracks=[vocal_track, drums_track],
        return_tracks=[ret_reverb],
        scenes=[],
        master_track=master,
    )
    app = SimpleNamespace(view=SimpleNamespace(focus_view=lambda _name: None))
    surface = SimpleNamespace(song=lambda: song, application=lambda: app)
    return LiveBackend(surface), song


def test_arrangement_clip_duplicate_active_and_warp_markers() -> None:
    backend, song = _backend_stub()

    dup = dispatch_command(
        backend,
        "arrangement_clip_duplicate",
        {"track": 0, "index": 0, "start_time": 48.0},
    )
    assert dup["duplicated"] is True
    assert dup["index"] == 1
    assert dup["start_time"] == 48.0
    assert len(song.tracks[0].arrangement_clips) == 2

    assert dispatch_command(backend, "arrangement_clip_active_get", {"track": 0, "index": 0}) == {
        "track": 0,
        "index": 0,
        "active": True,
        "muted": False,
    }
    assert dispatch_command(
        backend, "arrangement_clip_active_set", {"track": 0, "index": 0, "value": False}
    ) == {"track": 0, "index": 0, "active": False, "muted": True}

    added = dispatch_command(
        backend,
        "arrangement_clip_warp_marker_add",
        {"track": 0, "index": 0, "beat_time": 4.0, "sample_time": 2.0},
    )
    assert added["created"] is True
    listed = dispatch_command(
        backend, "arrangement_clip_warp_marker_list", {"track": 0, "index": 0}
    )
    assert len(listed["warp_markers"]) == 2
    assert json.loads(json.dumps(listed))["warp_markers"][0] == {
        "beat_time": 0.0,
        "sample_time": 0.0,
    }
    moved = dispatch_command(
        backend,
        "arrangement_clip_warp_marker_move",
        {"track": 0, "index": 0, "beat_time": 4.0, "distance": 0.5},
    )
    assert moved["moved"] is True
    removed = dispatch_command(
        backend,
        "arrangement_clip_warp_marker_remove",
        {"track": 0, "index": 0, "beat_time": 4.5},
    )
    assert removed["removed"] is True
    assert len(song.tracks[0].arrangement_clips[0].warp_markers) == 1


def test_device_chain_send_and_choke_group_and_return_panning_and_mixer_snapshot() -> None:
    backend, _song = _backend_stub()

    send_res = dispatch_command(
        backend,
        "device_chain_send_set",
        {
            "track_ref": {"mode": "index", "index": 1},
            "device_ref": {"mode": "index", "index": 0},
            "chain_ref": {"mode": "note", "note": 42},
            "send": 0,
            "value": 0.35,
        },
    )
    assert send_res["send"] == 0
    assert send_res["value"] == 0.35
    assert send_res["sends"] == [0.35, 0.2]

    choke_res = dispatch_command(
        backend,
        "device_chain_choke_group_set",
        {
            "track_ref": {"mode": "index", "index": 1},
            "device_ref": {"mode": "index", "index": 0},
            "chain_ref": {"mode": "note", "note": 46},
            "group": 1,
        },
    )
    assert choke_res["choke_group"] == 1

    with pytest.raises(CommandError) as bad_choke:
        dispatch_command(
            backend,
            "device_chain_choke_group_set",
            {
                "track_ref": {"mode": "index", "index": 1},
                "device_ref": {"mode": "index", "index": 0},
                "chain_ref": {"mode": "note", "note": 46},
                "group": 17,
            },
        )
    assert bad_choke.value.code == "INVALID_ARGUMENT"

    assert dispatch_command(
        backend, "return_track_panning_set", {"return_track": 0, "value": -0.25}
    ) == {"return_track": 0, "panning": -0.25}
    assert dispatch_command(backend, "return_track_panning_get", {"return_track": 0}) == {
        "return_track": 0,
        "panning": -0.25,
    }

    snap = dispatch_command(backend, "mixer_snapshot", {})
    assert len(snap["tracks"]) == 2
    assert snap["tracks"][0]["sends"] == [0.25]
    assert snap["return_tracks"][0]["panning"] == -0.25
    assert snap["master_track"]["cue_volume"] == 0.5


class _FakeDepthClient:
    def arrangement_clip_duplicate(
        self, track: int, index: int, start_time: float
    ) -> dict[str, object]:
        return {
            "track": track,
            "source_index": index,
            "index": index + 1,
            "start_time": start_time,
            "duplicated": True,
        }

    def arrangement_clip_active_get(self, track: int, index: int) -> dict[str, object]:
        return {"track": track, "index": index, "active": True, "muted": False}

    def arrangement_clip_active_set(self, track: int, index: int, value: bool) -> dict[str, object]:
        return {"track": track, "index": index, "active": value, "muted": not value}

    def arrangement_clip_warp_marker_list(self, track: int, index: int) -> dict[str, object]:
        return {"track": track, "index": index, "warp_markers": []}

    def arrangement_clip_warp_marker_add(
        self, track: int, index: int, beat_time: float, sample_time: float | None = None
    ) -> dict[str, object]:
        return {
            "track": track,
            "index": index,
            "beat_time": beat_time,
            "sample_time": sample_time,
            "created": True,
        }

    def arrangement_clip_warp_marker_move(
        self, track: int, index: int, beat_time: float, distance: float
    ) -> dict[str, object]:
        return {
            "track": track,
            "index": index,
            "beat_time": beat_time,
            "distance": distance,
            "moved": True,
        }

    def arrangement_clip_warp_marker_remove(
        self, track: int, index: int, beat_time: float
    ) -> dict[str, object]:
        return {"track": track, "index": index, "beat_time": beat_time, "removed": True}

    def device_chain_send_set(self, **kwargs: object) -> dict[str, object]:
        return {"send": kwargs["send"], "value": kwargs["value"], "chain_ref": kwargs["chain_ref"]}

    def device_chain_choke_group_set(self, **kwargs: object) -> dict[str, object]:
        return {"choke_group": kwargs["group"], "chain_ref": kwargs["chain_ref"]}

    def return_track_panning_get(self, return_track: int) -> dict[str, object]:
        return {"return_track": return_track, "panning": 0.1}

    def return_track_panning_set(self, return_track: int, value: float) -> dict[str, object]:
        return {"return_track": return_track, "panning": value}

    def mixer_snapshot(self) -> dict[str, object]:
        return {"tracks": [], "return_tracks": [], "master_track": {"name": "Master"}}


def test_branch2_cli_commands(runner, cli_app, monkeypatch) -> None:
    from ableton_cli.commands import arrangement, device, mixer, return_track

    fake = _FakeDepthClient()
    for mod in (arrangement, device, mixer, return_track):
        monkeypatch.setattr(mod, "get_client", lambda ctx: fake)

    for argv, key, val in (
        (
            ["--output", "json", "arrangement", "clip", "duplicate", "0", "0", "--start", "32"],
            "duplicated",
            True,
        ),
        (["--output", "json", "arrangement", "clip", "active", "get", "0", "0"], "active", True),
        (
            ["--output", "json", "arrangement", "clip", "active", "set", "0", "0", "false"],
            "muted",
            True,
        ),
        (
            ["--output", "json", "arrangement", "clip", "warp-marker", "list", "0", "0"],
            "warp_markers",
            [],
        ),
        (
            [
                "--output",
                "json",
                "arrangement",
                "clip",
                "warp-marker",
                "add",
                "0",
                "0",
                "--beat-time",
                "4.0",
                "--sample-time",
                "2.0",
            ],
            "created",
            True,
        ),
        (
            [
                "--output",
                "json",
                "arrangement",
                "clip",
                "warp-marker",
                "move",
                "0",
                "0",
                "--beat-time",
                "4.0",
                "--distance",
                "0.25",
            ],
            "moved",
            True,
        ),
        (
            [
                "--output",
                "json",
                "arrangement",
                "clip",
                "warp-marker",
                "remove",
                "0",
                "0",
                "--beat-time",
                "4.25",
            ],
            "removed",
            True,
        ),
        (
            [
                "--output",
                "json",
                "device",
                "chains",
                "send",
                "set",
                "0",
                "0.35",
                "--track-index",
                "1",
                "--device-index",
                "0",
                "--note",
                "42",
            ],
            "value",
            0.35,
        ),
        (
            [
                "--output",
                "json",
                "device",
                "chains",
                "choke-group",
                "set",
                "1",
                "--track-index",
                "1",
                "--device-index",
                "0",
                "--note",
                "46",
            ],
            "choke_group",
            1,
        ),
        (["--output", "json", "return-track", "panning", "get", "0"], "panning", 0.1),
        (
            ["--output", "json", "return-track", "panning", "set", "0", "--", "-0.2"],
            "panning",
            -0.2,
        ),
        (["--output", "json", "mixer", "snapshot"], "master_track", {"name": "Master"}),
    ):
        res = runner.invoke(cli_app, argv)
        assert res.exit_code == 0, res.output
        assert json.loads(res.stdout)["result"][key] == val
