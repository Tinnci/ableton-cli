"""Extra arrangement clip operations: duplicate, active/mute, and warp markers."""

from __future__ import annotations

from typing import Any

from .base import _invalid_argument, _not_supported_by_live_api, _serialize_warp_markers


class LiveBackendArrangementClipsExtraMixin:
    def _require_arrangement_audio_clip(self, track: int, index: int, *, action: str) -> Any:
        clip = self._arrangement_clip_at(track, index)
        if not bool(getattr(clip, "is_audio_clip", False)):
            raise _invalid_argument(
                message=f"arrangement clip at index {index} is not an audio clip",
                hint=f"Select an audio arrangement clip before {action}.",
            )
        return clip

    def arrangement_clip_duplicate(
        self,
        track: int,
        index: int,
        start_time: float,
    ) -> dict[str, Any]:
        target_start = float(start_time)
        if target_start < 0.0:
            raise _invalid_argument(
                message=f"start_time must be >= 0, got {start_time}",
                hint="Use a non-negative beat position.",
            )
        source = self._arrangement_clip_at(track, index)
        target_track = self._ctx._track_at(track)
        duplicate = getattr(target_track, "duplicate_clip_to_arrangement", None)
        if not callable(duplicate):
            raise _not_supported_by_live_api(
                message="Arrangement clip duplication API is not available in Live API",
                hint="Use a Live version exposing track.duplicate_clip_to_arrangement.",
            )
        self._focus_arranger_view()
        duplicate(source, target_start)
        new_index = self._created_arrangement_clip_index(track, target_start)
        created = self._arrangement_clip_at(track, new_index)
        return {
            "track": track,
            "source_index": index,
            "index": new_index,
            "start_time": float(getattr(created, "start_time", target_start)),
            "name": str(getattr(created, "name", "")),
            "duplicated": True,
        }

    def arrangement_clip_active_get(self, track: int, index: int) -> dict[str, Any]:
        clip = self._arrangement_clip_at(track, index)
        if not hasattr(clip, "muted"):
            raise _not_supported_by_live_api(
                message="Arrangement clip active API is not available in Live API",
                hint="Use a Live version exposing clip.muted.",
            )
        muted = bool(clip.muted)
        return {"track": track, "index": index, "active": not muted, "muted": muted}

    def arrangement_clip_active_set(
        self,
        track: int,
        index: int,
        value: bool,
    ) -> dict[str, Any]:
        clip = self._arrangement_clip_at(track, index)
        if not hasattr(clip, "muted"):
            raise _not_supported_by_live_api(
                message="Arrangement clip active API is not available in Live API",
                hint="Use a Live version exposing clip.muted.",
            )
        clip.muted = not bool(value)
        muted = bool(clip.muted)
        return {"track": track, "index": index, "active": not muted, "muted": muted}

    def arrangement_clip_warp_marker_list(self, track: int, index: int) -> dict[str, Any]:
        clip = self._require_arrangement_audio_clip(
            track, index, action="reading arrangement warp markers"
        )
        markers = getattr(clip, "warp_markers", None)
        if markers is None:
            raise _not_supported_by_live_api(
                message="Clip warp marker list API is not available in Live API",
                hint="Use a Live version exposing clip.warp_markers.",
            )
        return {"track": track, "index": index, "warp_markers": _serialize_warp_markers(markers)}

    def arrangement_clip_warp_marker_add(
        self,
        track: int,
        index: int,
        beat_time: float,
        sample_time: float | None = None,
    ) -> dict[str, Any]:
        clip = self._require_arrangement_audio_clip(
            track, index, action="adding an arrangement warp marker"
        )
        add_marker = getattr(clip, "add_warp_marker", None)
        if not callable(add_marker):
            raise _not_supported_by_live_api(
                message="Clip warp marker write API is not available in Live API",
                hint="Use a Live version exposing clip.add_warp_marker.",
            )
        marker: dict[str, float] = {"beat_time": float(beat_time)}
        if sample_time is not None:
            marker["sample_time"] = float(sample_time)
        add_marker(marker)
        return {
            "track": track,
            "index": index,
            "beat_time": float(beat_time),
            "sample_time": float(sample_time) if sample_time is not None else None,
            "created": True,
        }

    def arrangement_clip_warp_marker_move(
        self,
        track: int,
        index: int,
        beat_time: float,
        distance: float,
    ) -> dict[str, Any]:
        clip = self._require_arrangement_audio_clip(
            track, index, action="moving an arrangement warp marker"
        )
        move_marker = getattr(clip, "move_warp_marker", None)
        if not callable(move_marker):
            raise _not_supported_by_live_api(
                message="Clip warp marker move API is not available in Live API",
                hint="Use a Live version exposing clip.move_warp_marker.",
            )
        move_marker(float(beat_time), float(distance))
        return {
            "track": track,
            "index": index,
            "beat_time": float(beat_time),
            "distance": float(distance),
            "moved": True,
        }

    def arrangement_clip_warp_marker_remove(
        self,
        track: int,
        index: int,
        beat_time: float,
    ) -> dict[str, Any]:
        clip = self._require_arrangement_audio_clip(
            track, index, action="removing an arrangement warp marker"
        )
        remove_marker = getattr(clip, "remove_warp_marker", None)
        if not callable(remove_marker):
            raise _not_supported_by_live_api(
                message="Clip warp marker remove API is not available in Live API",
                hint="Use a Live version exposing clip.remove_warp_marker.",
            )
        remove_marker(float(beat_time))
        return {
            "track": track,
            "index": index,
            "beat_time": float(beat_time),
            "removed": True,
        }
