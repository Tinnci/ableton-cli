"""Arrangement locator (cue point) commands."""

from __future__ import annotations

from typing import Any

from .base import _invalid_argument, _not_supported_by_live_api

_CUE_TIME_EPSILON = 1e-6


class LiveBackendArrangementLocatorsMixin:
    def _cue_points(self) -> list[Any]:
        song = self._ctx._song()
        cue_points = getattr(song, "cue_points", None)
        if cue_points is None:
            raise _not_supported_by_live_api(
                message="Cue points API is not available in Live API",
                hint="Use a Live version exposing song.cue_points.",
            )
        return list(cue_points)

    def _require_toggle_cue(self) -> Any:
        song = self._ctx._song()
        toggle = getattr(song, "set_or_delete_cue", None)
        if not callable(toggle):
            raise _not_supported_by_live_api(
                message="Cue point write API is not available in Live API",
                hint="Use a Live version exposing song.set_or_delete_cue.",
            )
        return toggle

    @staticmethod
    def _serialize_cue(index: int, cue: Any) -> dict[str, Any]:
        return {
            "index": index,
            "name": str(getattr(cue, "name", "")),
            "time": float(getattr(cue, "time", 0.0)),
        }

    def _resolve_cue(
        self,
        *,
        index: int | None,
        name: str | None,
    ) -> tuple[int, Any]:
        if (index is None) == (name is None):
            raise _invalid_argument(
                message="Pass exactly one of index or name to select a locator",
                hint="Use either --index or --name.",
            )
        cues = self._cue_points()
        if index is not None:
            if index < 0 or index >= len(cues):
                raise _invalid_argument(
                    message=f"locator index out of range: {index}",
                    hint="Use a valid index from 'arrangement locator list'.",
                )
            return index, cues[index]
        assert name is not None
        expected = name.strip()
        matches = [
            (pos, cue)
            for pos, cue in enumerate(cues)
            if str(getattr(cue, "name", "")).strip() == expected
        ]
        if not matches:
            raise _invalid_argument(
                message=f"locator name did not match any cue point: {expected!r}",
                hint="Use an exact locator name from 'arrangement locator list'.",
            )
        if len(matches) > 1:
            raise _invalid_argument(
                message=f"locator name matched multiple cue points: {expected!r}",
                hint="Use --index to disambiguate.",
            )
        return matches[0]

    def arrangement_locator_list(self) -> dict[str, Any]:
        cues = self._cue_points()
        return {
            "locators": [self._serialize_cue(index, cue) for index, cue in enumerate(cues)],
        }

    def arrangement_locator_add(self, time: float, name: str | None = None) -> dict[str, Any]:
        target_time = float(time)
        if target_time < 0.0:
            raise _invalid_argument(
                message=f"time must be >= 0, got {time}",
                hint="Use a non-negative beat position.",
            )
        cues = self._cue_points()
        for existing in cues:
            if abs(float(getattr(existing, "time", -1.0)) - target_time) < _CUE_TIME_EPSILON:
                raise _invalid_argument(
                    message=f"A locator already exists at beat {target_time}",
                    hint="Delete the existing locator first or choose a different beat time.",
                )
        toggle = self._require_toggle_cue()
        song = self._ctx._song()
        previous_time = float(song.current_song_time)
        song.current_song_time = target_time
        try:
            toggle()
        finally:
            song.current_song_time = previous_time
        updated_cues = self._cue_points()
        for index, cue in enumerate(updated_cues):
            if abs(float(getattr(cue, "time", -1.0)) - target_time) < _CUE_TIME_EPSILON:
                if name is not None:
                    cue.name = name
                return {**self._serialize_cue(index, cue), "created": True}
        raise _invalid_argument(
            message=f"Live did not create a locator at beat {target_time}",
            hint="Ensure Arrangement View is active and retry.",
        )

    def arrangement_locator_jump(
        self,
        index: int | None = None,
        name: str | None = None,
    ) -> dict[str, Any]:
        cue_index, cue = self._resolve_cue(index=index, name=name)
        jump = getattr(cue, "jump", None)
        if callable(jump):
            jump()
        else:
            self._ctx._song().current_song_time = float(getattr(cue, "time", 0.0))
        return {**self._serialize_cue(cue_index, cue), "jumped": True}

    def arrangement_locator_delete(
        self,
        index: int | None = None,
        name: str | None = None,
    ) -> dict[str, Any]:
        cue_index, cue = self._resolve_cue(index=index, name=name)
        payload = self._serialize_cue(cue_index, cue)
        toggle = self._require_toggle_cue()
        song = self._ctx._song()
        previous_time = float(song.current_song_time)
        song.current_song_time = float(payload["time"])
        try:
            toggle()
        finally:
            song.current_song_time = previous_time
        return {**payload, "deleted": True}
