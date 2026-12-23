"""Stable refs against Live-like objects.

Live's Python API hands out a new wrapper on every access, so ``is`` never
matches the same track or device twice. The wrappers compare equal and expose
``_live_ptr``, the address of the underlying Live object. Refs must follow
that object, not the position it happened to occupy when the ref was issued.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from test_live_backend import _Chain, _Device, _Parameter, _ProxyIdentitySong, _SurfaceStub
from test_live_backend_device_control import _EditableTrack

from remote_script.AbletonCliRemote.command_backend import CommandError
from remote_script.AbletonCliRemote.live_backend import LiveBackend


class _LiveWrapper:
    """A fresh wrapper per access, identified by ``_live_ptr`` like Live's API objects."""

    __slots__ = ("_wrapped",)

    def __init__(self, wrapped: Any) -> None:
        object.__setattr__(self, "_wrapped", wrapped)

    @property
    def _live_ptr(self) -> int:
        return id(self._wrapped)

    def __getattr__(self, name: str) -> Any:
        value = getattr(self._wrapped, name)
        if name in {"devices", "parameters", "chains"}:
            return [_LiveWrapper(item) for item in value]
        if name == "view":
            return SimpleNamespace(selected_device=_LiveWrapper(value.selected_device))
        return value

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self._wrapped, name, value)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _LiveWrapper) and self._live_ptr == other._live_ptr

    def __hash__(self) -> int:
        return hash(self._live_ptr)


class _LiveSong(_ProxyIdentitySong):
    @property
    def tracks(self) -> list[_LiveWrapper]:
        return [_LiveWrapper(track) for track in self._stable_tracks]

    @tracks.setter
    def tracks(self, value: list[Any]) -> None:
        self._stable_tracks = list(value)

    def move_device(self, device: _LiveWrapper, target: _LiveWrapper, position: int) -> None:
        devices = target._wrapped.devices
        devices.remove(device._wrapped)
        devices.insert(position, device._wrapped)


class _LiveSurfaceStub(_SurfaceStub):
    def __init__(self) -> None:
        super().__init__()
        self._song_obj = _LiveSong()


def _backend(*device_names: str) -> LiveBackend:
    surface = _LiveSurfaceStub()
    track = _EditableTrack(name="1-Audio", has_audio_input=True, has_midi_input=False)
    track.devices = [
        _Device(name, "AudioEffect", [_Parameter("Gain", 0.0)]) for name in device_names
    ]
    surface.song().tracks = [track]
    return LiveBackend(surface)


def _device_refs(backend: LiveBackend) -> list[tuple[str, str]]:
    return [
        (device["name"], device["stable_ref"]) for device in backend.get_track_info(0)["devices"]
    ]


def _stable(ref: str) -> dict[str, str]:
    return {"mode": "stable_ref", "stable_ref": ref}


def test_inserting_a_device_gives_it_a_new_ref_and_keeps_existing_refs() -> None:
    backend = _backend("Compressor")
    [(_, compressor_ref)] = _device_refs(backend)

    inserted = backend.device_insert(0, "Utility", 0)

    assert inserted["device_stable_ref"] != compressor_ref
    assert _device_refs(backend) == [
        ("Utility", inserted["device_stable_ref"]),
        ("Compressor", compressor_ref),
    ]


def test_a_device_ref_follows_the_device_when_it_moves() -> None:
    backend = _backend("Compressor", "Utility")
    [(_, compressor_ref), (_, utility_ref)] = _device_refs(backend)

    backend.device_move(0, 1, 0)

    assert backend.resolve_device_ref(0, _stable(compressor_ref)) == 1
    assert _device_refs(backend) == [("Utility", utility_ref), ("Compressor", compressor_ref)]


def test_a_deleted_device_ref_is_stale_instead_of_naming_its_successor() -> None:
    backend = _backend("Compressor", "Utility")
    [(_, compressor_ref), _] = _device_refs(backend)

    backend.device_delete(0, 0)

    with pytest.raises(CommandError) as raised:
        backend.resolve_device_ref(0, _stable(compressor_ref))
    assert raised.value.message == f"Stale device stable_ref: {compressor_ref}"


def test_a_track_ref_follows_the_track_when_a_track_is_inserted_before_it() -> None:
    backend = _backend("Compressor")
    [track_ref] = [track["stable_ref"] for track in backend.tracks_list()["tracks"]]

    backend.context._song().create_midi_track(0)

    refs = [track["stable_ref"] for track in backend.tracks_list()["tracks"]]
    assert refs[1] == track_ref
    assert refs[0] != track_ref
    assert backend.resolve_track_ref(_stable(track_ref)) == 1


def test_the_selected_device_is_found_through_a_fresh_wrapper() -> None:
    backend = _backend("Compressor", "Utility")
    track = backend.context._song()._stable_tracks[0]
    track.view = SimpleNamespace(selected_device=track.devices[1])

    assert backend.resolve_device_ref(0, {"mode": "selected"}) == 1


def _backend_with_nested_drum_rack() -> LiveBackend:
    surface = _LiveSurfaceStub()
    track = _EditableTrack(name="Drums", has_audio_input=False, has_midi_input=True)
    ride_simpler = _Device("Ride Brush", "OriginalSimpler", [_Parameter("Pan", 0.0, -1.0, 1.0)])
    drum_chain = _Chain("Ride", devices=[ride_simpler], in_note=51)
    drum_rack = _Device(
        "Jazzy Kit",
        "DrumGroupDevice",
        [_Parameter("Device On", 1.0)],
        can_have_chains=True,
        chains=[drum_chain],
    )
    outer_chain = _Chain("Jazzy Kit", devices=[drum_rack])
    outer_rack = _Device(
        "Jazzy Kit",
        "InstrumentGroupDevice",
        [_Parameter("Device On", 1.0)],
        can_have_chains=True,
        chains=[outer_chain],
    )
    track.devices = [outer_rack]
    surface.song().tracks = [track]
    return LiveBackend(surface)


def test_nested_rack_device_ref_resolves_through_live_wrappers() -> None:
    backend = _backend_with_nested_drum_rack()

    drum_ref = backend.device_chains_list(0, 0)["chains"][0]["devices"][0]["stable_ref"]
    drum_path = backend.resolve_device_ref(0, _stable(drum_ref))
    assert drum_path == (0, 0, 0)

    drum_chains = backend.device_chains_list(0, drum_path)
    assert drum_chains["chains"][0]["in_note"] == 51
    simpler_ref = drum_chains["chains"][0]["devices"][0]["stable_ref"]
    simpler_path = backend.resolve_device_ref(0, _stable(simpler_ref))
    assert simpler_path == (0, 0, 0, 0, 0)


def test_nested_rack_device_ref_follows_outer_rack_move() -> None:
    backend = _backend_with_nested_drum_rack()
    drum_ref = backend.device_chains_list(0, 0)["chains"][0]["devices"][0]["stable_ref"]

    backend.device_insert(0, "Utility", 0)

    assert backend.resolve_device_ref(0, _stable(drum_ref)) == (1, 0, 0)


def test_deleted_nested_device_ref_becomes_stale() -> None:
    backend = _backend_with_nested_drum_rack()
    drum_ref = backend.device_chains_list(0, 0)["chains"][0]["devices"][0]["stable_ref"]
    outer_rack = backend.context._song()._stable_tracks[0].devices[0]
    outer_rack.chains[0].devices.clear()

    with pytest.raises(CommandError) as raised:
        backend.resolve_device_ref(0, _stable(drum_ref))
    assert raised.value.message == f"Stale device stable_ref: {drum_ref}"


def test_selected_nested_rack_device_resolves_to_chain_path() -> None:
    backend = _backend_with_nested_drum_rack()
    track = backend.context._song()._stable_tracks[0]
    drum_rack = track.devices[0].chains[0].devices[0]
    track.view = SimpleNamespace(selected_device=drum_rack)

    assert backend.resolve_device_ref(0, {"mode": "selected"}) == (0, 0, 0)
