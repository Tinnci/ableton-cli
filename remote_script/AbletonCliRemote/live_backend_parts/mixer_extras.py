"""Return-track panning and full mixer snapshot controls."""

from __future__ import annotations

from typing import Any

from ..command_backend import MAX_PANNING, MIN_PANNING
from .base import _invalid_argument


class LiveBackendMixerExtrasMixin:
    def return_track_panning_get(self, return_track: int) -> dict[str, Any]:
        target = self._ctx._return_track_at(return_track)
        return {
            "return_track": return_track,
            "panning": float(target.mixer_device.panning.value),
        }

    def return_track_panning_set(self, return_track: int, value: float) -> dict[str, Any]:
        if value < MIN_PANNING or value > MAX_PANNING:
            raise _invalid_argument(
                message=f"value must be between {MIN_PANNING} and {MAX_PANNING}",
                hint="Use a normalized panning value in [-1.0, 1.0].",
            )
        target = self._ctx._return_track_at(return_track)
        target.mixer_device.panning.value = float(value)
        return {
            "return_track": return_track,
            "panning": float(target.mixer_device.panning.value),
        }

    @staticmethod
    def _compact_devices(track: Any) -> list[dict[str, Any]]:
        return [
            {
                "index": index,
                "name": str(getattr(device, "name", "")),
                "class_name": str(getattr(device, "class_name", "")),
            }
            for index, device in enumerate(list(getattr(track, "devices", [])))
        ]

    @staticmethod
    def _track_kind(track: Any) -> str:
        has_audio = bool(getattr(track, "has_audio_input", False))
        has_midi = bool(getattr(track, "has_midi_input", False))
        if has_midi and not has_audio:
            return "midi"
        if has_audio and not has_midi:
            return "audio"
        return "group" if bool(getattr(track, "is_foldable", False)) else "other"

    def mixer_snapshot(self) -> dict[str, Any]:
        song = self._ctx._song()
        tracks_payload = []
        for index, track in enumerate(list(getattr(song, "tracks", []))):
            mixer = track.mixer_device
            sends = [float(send.value) for send in list(getattr(mixer, "sends", []) or [])]
            tracks_payload.append(
                {
                    "index": index,
                    "name": str(getattr(track, "name", "")),
                    "kind": self._track_kind(track),
                    "volume": float(mixer.volume.value),
                    "panning": float(mixer.panning.value),
                    "mute": bool(getattr(track, "mute", False)),
                    "solo": bool(getattr(track, "solo", False)),
                    "arm": bool(getattr(track, "arm", False)),
                    "sends": sends,
                    "devices": self._compact_devices(track),
                }
            )
        returns_payload = []
        for index, rtrack in enumerate(list(getattr(song, "return_tracks", []))):
            mixer = rtrack.mixer_device
            returns_payload.append(
                {
                    "index": index,
                    "name": str(getattr(rtrack, "name", f"Return {index}")),
                    "volume": float(mixer.volume.value),
                    "panning": float(mixer.panning.value),
                    "mute": bool(getattr(rtrack, "mute", False)),
                    "solo": bool(getattr(rtrack, "solo", False)),
                    "devices": self._compact_devices(rtrack),
                }
            )
        master = song.master_track
        master_mixer = master.mixer_device
        crossfader = getattr(master_mixer, "crossfader", None)
        cue_volume = getattr(master_mixer, "cue_volume", None)
        master_payload = {
            "name": str(getattr(master, "name", "Master")),
            "volume": float(master_mixer.volume.value),
            "panning": float(master_mixer.panning.value),
            "crossfader": float(crossfader.value) if crossfader is not None else None,
            "cue_volume": float(cue_volume.value) if cue_volume is not None else None,
            "devices": self._compact_devices(master),
        }
        return {
            "tracks": tracks_payload,
            "return_tracks": returns_payload,
            "master_track": master_payload,
        }
