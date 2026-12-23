"""Transport metronome, arrangement loop, and time-signature controls."""

from __future__ import annotations

from typing import Any

from .base import _invalid_argument, _not_supported_by_live_api

_VALID_SIGNATURE_DENOMINATORS = frozenset({1, 2, 4, 8, 16})
_MIN_SIGNATURE_NUMERATOR = 1
_MAX_SIGNATURE_NUMERATOR = 99


class LiveBackendTransportControlsMixin:
    def transport_metronome_get(self) -> dict[str, Any]:
        song = self._ctx._song()
        if not hasattr(song, "metronome"):
            raise _not_supported_by_live_api(
                message="Metronome API is not available in Live API",
                hint="Use a Live version exposing song.metronome.",
            )
        return {"metronome": bool(song.metronome)}

    def transport_metronome_set(self, value: bool) -> dict[str, Any]:
        song = self._ctx._song()
        if not hasattr(song, "metronome"):
            raise _not_supported_by_live_api(
                message="Metronome API is not available in Live API",
                hint="Use a Live version exposing song.metronome.",
            )
        song.metronome = bool(value)
        return {"metronome": bool(song.metronome)}

    def _require_loop_song(self) -> Any:
        song = self._ctx._song()
        if not all(hasattr(song, attr) for attr in ("loop", "loop_start", "loop_length")):
            raise _not_supported_by_live_api(
                message="Arrangement loop API is not available in Live API",
                hint="Use a Live version exposing song.loop, loop_start, and loop_length.",
            )
        return song

    def transport_loop_get(self) -> dict[str, Any]:
        song = self._require_loop_song()
        return {
            "enabled": bool(song.loop),
            "start": float(song.loop_start),
            "length": float(song.loop_length),
        }

    def transport_loop_set(
        self,
        enabled: bool | None = None,
        start: float | None = None,
        length: float | None = None,
    ) -> dict[str, Any]:
        if enabled is None and start is None and length is None:
            raise _invalid_argument(
                message="At least one of enabled, start, or length must be provided",
                hint="Pass --enabled/--no-enabled, --start, or --length.",
            )
        if start is not None and float(start) < 0.0:
            raise _invalid_argument(
                message=f"start must be >= 0, got {start}",
                hint="Use a non-negative beat position for loop start.",
            )
        if length is not None and float(length) <= 0.0:
            raise _invalid_argument(
                message=f"length must be > 0, got {length}",
                hint="Use a positive beat length for the loop brace.",
            )
        song = self._require_loop_song()
        if start is not None:
            song.loop_start = float(start)
        if length is not None:
            song.loop_length = float(length)
        if enabled is not None:
            song.loop = bool(enabled)
        return self.transport_loop_get()

    def _require_signature_song(self) -> Any:
        song = self._ctx._song()
        if not (hasattr(song, "signature_numerator") and hasattr(song, "signature_denominator")):
            raise _not_supported_by_live_api(
                message="Time signature API is not available in Live API",
                hint=(
                    "Use a Live version exposing song.signature_numerator "
                    "and signature_denominator."
                ),
            )
        return song

    def transport_signature_get(self) -> dict[str, Any]:
        song = self._require_signature_song()
        return {
            "numerator": int(song.signature_numerator),
            "denominator": int(song.signature_denominator),
        }

    def transport_signature_set(self, numerator: int, denominator: int) -> dict[str, Any]:
        if not _MIN_SIGNATURE_NUMERATOR <= numerator <= _MAX_SIGNATURE_NUMERATOR:
            raise _invalid_argument(
                message=f"numerator must be between 1 and 99, got {numerator}",
                hint="Use a time-signature numerator in 1..99 (e.g. 4 or 3).",
            )
        if denominator not in _VALID_SIGNATURE_DENOMINATORS:
            raise _invalid_argument(
                message=f"denominator must be one of 1, 2, 4, 8, 16, got {denominator}",
                hint="Use a valid time-signature denominator (1, 2, 4, 8, or 16).",
            )
        song = self._require_signature_song()
        song.signature_numerator = int(numerator)
        song.signature_denominator = int(denominator)
        return self.transport_signature_get()
