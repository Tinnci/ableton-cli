from __future__ import annotations

from typing import Any

from .base import _invalid_argument, _not_supported_by_live_api

_MACRO_NAME_PREFIX = "Macro "


class LiveBackendDeviceRacksMixin:
    """Rack chain traversal and macro parameter control.

    Split from ``devices.py`` by domain: this module owns Rack-specific
    traversal (chains, drum-rack-adjacent macro parameters), while
    ``devices.py`` owns flat device/parameter listing and standard
    synth/effect helpers.
    """

    def _require_rack_device(self, target_device: Any) -> Any:
        chains = getattr(target_device, "chains", None)
        if not getattr(target_device, "can_have_chains", False):
            raise _invalid_argument(
                message="Device does not support chains (not a Rack device)",
                hint="Target an Instrument/Audio Effect/Drum Rack device.",
            )
        if chains is None:
            raise _not_supported_by_live_api(
                message="Device chains API is not available in Live API",
                hint="Use a Live version exposing device.chains (Live 12+).",
            )
        return chains

    @staticmethod
    def _chain_in_note(chain: Any) -> int | None:
        raw_note = getattr(chain, "in_note", None)
        if isinstance(raw_note, bool) or not isinstance(raw_note, int):
            return None
        return raw_note if 0 <= raw_note <= 127 else None

    @staticmethod
    def _chain_choke_group(chain: Any) -> int | None:
        raw_choke = getattr(chain, "choke_group", None)
        if isinstance(raw_choke, bool) or not isinstance(raw_choke, int):
            return None
        return raw_choke

    @classmethod
    def _chain_mixer_state(cls, chain: Any) -> dict[str, Any]:
        mixer = getattr(chain, "mixer_device", None)
        volume_param = getattr(mixer, "volume", None) if mixer is not None else None
        panning_param = getattr(mixer, "panning", None) if mixer is not None else None
        sends_raw = list(getattr(mixer, "sends", []) or []) if mixer is not None else []
        return {
            "in_note": cls._chain_in_note(chain),
            "choke_group": cls._chain_choke_group(chain),
            "mute": bool(getattr(chain, "mute", False)),
            "solo": bool(getattr(chain, "solo", False)),
            "volume": float(volume_param.value) if volume_param is not None else None,
            "panning": float(panning_param.value) if panning_param is not None else None,
            "sends": [float(send.value) for send in sends_raw],
        }

    def device_chains_list(self, track: int, device: int | tuple[int, ...]) -> dict[str, Any]:
        target_device = self._ctx._device_at(track, device)
        chains = list(self._require_rack_device(target_device))

        chains_payload = []
        for chain_index, chain in enumerate(chains):
            chain_devices = list(getattr(chain, "devices", []))
            devices_payload = []
            for chain_device_index, chain_device in enumerate(chain_devices):
                chain_path = self._chain_device_path(device, chain_index, chain_device_index)
                stable_ref = self._ctx._device_stable_ref_for(track, chain_path)
                devices_payload.append(
                    {
                        "index": chain_device_index,
                        "name": str(getattr(chain_device, "name", "")),
                        "class_name": str(getattr(chain_device, "class_name", "")),
                        "stable_ref": stable_ref,
                    }
                )
            chains_payload.append(
                {
                    "index": chain_index,
                    "name": str(getattr(chain, "name", "")),
                    **self._chain_mixer_state(chain),
                    "devices": devices_payload,
                }
            )
        return {"track": self._ctx._track_field(track), "device": device, "chains": chains_payload}

    def _resolve_chain(self, chains: list[Any], chain_ref: dict[str, Any]) -> tuple[int, Any]:
        mode = str(chain_ref["mode"])
        if mode == "index":
            index = int(chain_ref["index"])
            if index < 0 or index >= len(chains):
                raise _invalid_argument(
                    message=f"chain_index out of range: {index}",
                    hint=(
                        f"Use a chain_index in 0..{max(len(chains) - 1, 0)} "
                        "(see 'device chains list')."
                    ),
                )
            return index, chains[index]
        if mode == "name":
            expected = str(chain_ref["name"]).strip()
            matches = [
                (index, chain)
                for index, chain in enumerate(chains)
                if str(getattr(chain, "name", "")).strip() == expected
            ]
            if not matches:
                raise _invalid_argument(
                    message=f"chain name did not match any chain: {expected!r}",
                    hint="Use an exact chain name from 'device chains list'.",
                )
            if len(matches) > 1:
                raise _invalid_argument(
                    message=f"chain name matched multiple chains: {expected!r}",
                    hint="Use --chain-index or --note to disambiguate.",
                )
            return matches[0]
        if mode == "note":
            target_note = int(chain_ref["note"])
            matches = [
                (index, chain)
                for index, chain in enumerate(chains)
                if self._chain_in_note(chain) == target_note
            ]
            if not matches:
                raise _invalid_argument(
                    message=f"No drum chain receives MIDI note {target_note}",
                    hint="Check pad MIDI notes with 'device chains list' on the Drum Rack.",
                )
            if len(matches) > 1:
                raise _invalid_argument(
                    message=f"Multiple drum chains receive MIDI note {target_note}",
                    hint="Use --chain-index or --chain-name to disambiguate.",
                )
            return matches[0]
        raise _invalid_argument(
            message=f"Unsupported chain selector mode: {mode}",
            hint="Use mode index, name, or note.",
        )

    @staticmethod
    def _set_chain_mixer_param(
        chain: Any, attr: str, value: float, default_bounds: tuple[float, float]
    ) -> None:
        mixer = getattr(chain, "mixer_device", None)
        param = getattr(mixer, attr, None) if mixer is not None else None
        if param is None:
            raise _not_supported_by_live_api(
                message=f"Chain mixer {attr} API is not available in Live API",
                hint=f"Use a Rack chain exposing mixer_device.{attr}.",
            )
        low = float(getattr(param, "min", default_bounds[0]))
        high = float(getattr(param, "max", default_bounds[1]))
        if value < low or value > high:
            raise _invalid_argument(
                message=f"chain {attr} {value} is outside range [{low}, {high}]",
                hint=f"Use a {attr} value between {low} and {high}.",
            )
        param.value = float(value)

    @staticmethod
    def _set_chain_bool_attr(chain: Any, attr: str, value: bool) -> None:
        if not hasattr(chain, attr):
            raise _not_supported_by_live_api(
                message=f"Chain {attr} API is not available in Live API",
                hint=f"Use a Live version exposing chain.{attr}.",
            )
        setattr(chain, attr, bool(value))

    def device_chain_mixer_set(
        self,
        track: int,
        device: int | tuple[int, ...],
        chain_ref: dict[str, Any],
        volume: float | None = None,
        panning: float | None = None,
        mute: bool | None = None,
        solo: bool | None = None,
    ) -> dict[str, Any]:
        if volume is None and panning is None and mute is None and solo is None:
            raise _invalid_argument(
                message="At least one mixer field (volume, panning, mute, solo) must be provided",
                hint="Pass volume, panning, mute, or solo.",
            )
        target_device = self._ctx._device_at(track, device)
        chains = list(self._require_rack_device(target_device))
        chain_index, chain = self._resolve_chain(chains, chain_ref)
        if volume is not None:
            self._set_chain_mixer_param(chain, "volume", float(volume), (0.0, 1.0))
        if panning is not None:
            self._set_chain_mixer_param(chain, "panning", float(panning), (-1.0, 1.0))
        if mute is not None:
            self._set_chain_bool_attr(chain, "mute", mute)
        if solo is not None:
            self._set_chain_bool_attr(chain, "solo", solo)
        return {
            "track": self._ctx._track_field(track),
            "device": device,
            "chain_index": chain_index,
            "name": str(getattr(chain, "name", "")),
            **self._chain_mixer_state(chain),
        }

    def device_chain_send_set(
        self,
        track: int,
        device: int | tuple[int, ...],
        chain_ref: dict[str, Any],
        send: int,
        value: float,
    ) -> dict[str, Any]:
        target_device = self._ctx._device_at(track, device)
        chains = list(self._require_rack_device(target_device))
        chain_index, chain = self._resolve_chain(chains, chain_ref)
        mixer = getattr(chain, "mixer_device", None)
        sends = list(getattr(mixer, "sends", []) or []) if mixer is not None else []
        if not sends:
            raise _not_supported_by_live_api(
                message="Chain mixer sends API is not available on this Rack chain",
                hint="Add a Return Chain to the Drum Rack so chain sends exist.",
            )
        if send < 0 or send >= len(sends):
            raise _invalid_argument(
                message=f"chain send out of range: {send}",
                hint=f"Use a 0-based send index in 0..{len(sends) - 1}.",
            )
        param = sends[send]
        low = float(getattr(param, "min", 0.0))
        high = float(getattr(param, "max", 1.0))
        if value < low or value > high:
            raise _invalid_argument(
                message=f"chain send value {value} is outside range [{low}, {high}]",
                hint=f"Use a send value between {low} and {high}.",
            )
        param.value = float(value)
        return {
            "track": self._ctx._track_field(track),
            "device": device,
            "chain_index": chain_index,
            "name": str(getattr(chain, "name", "")),
            "send": send,
            "value": float(param.value),
            **self._chain_mixer_state(chain),
        }

    def device_chain_choke_group_set(
        self,
        track: int,
        device: int | tuple[int, ...],
        chain_ref: dict[str, Any],
        group: int,
    ) -> dict[str, Any]:
        if group < 0 or group > 16:
            raise _invalid_argument(
                message=f"choke_group must be between 0 and 16, got {group}",
                hint="Use 0 for None or 1..16 for a Drum Rack choke group.",
            )
        target_device = self._ctx._device_at(track, device)
        chains = list(self._require_rack_device(target_device))
        chain_index, chain = self._resolve_chain(chains, chain_ref)
        if not hasattr(chain, "choke_group"):
            raise _not_supported_by_live_api(
                message="Chain choke_group API is not available on this Rack chain",
                hint="Target a Drum Rack chain (DrumChain) that supports choke_group.",
            )
        chain.choke_group = int(group)
        return {
            "track": self._ctx._track_field(track),
            "device": device,
            "chain_index": chain_index,
            "name": str(getattr(chain, "name", "")),
            **self._chain_mixer_state(chain),
        }

    @staticmethod
    def _chain_device_path(
        device: int | tuple[int, ...], chain_index: int, chain_device_index: int
    ) -> tuple[int, ...]:
        base = (device,) if isinstance(device, int) else tuple(device)
        return (*base, chain_index, chain_device_index)

    def _macro_positions(self, target_device: Any) -> list[int]:
        # Match on original_name: mapped macros on preset racks are usually
        # renamed, but Live keeps original_name at "Macro N".
        parameters = list(getattr(target_device, "parameters", []))
        return [
            index
            for index, parameter in enumerate(parameters)
            if str(
                getattr(parameter, "original_name", None) or getattr(parameter, "name", "")
            ).startswith(_MACRO_NAME_PREFIX)
        ]

    def device_macro_list(self, track: int, device: int | tuple[int, ...]) -> dict[str, Any]:
        target_device = self._ctx._device_at(track, device)
        self._require_rack_device(target_device)
        parameters = list(getattr(target_device, "parameters", []))

        macros_payload = []
        for macro_index, param_index in enumerate(self._macro_positions(target_device)):
            parameter = parameters[param_index]
            stable_ref = (
                self._ctx._parameter_stable_ref(
                    parameter,
                    track_index=track,
                    device_index=device,
                    parameter_index=param_index,
                )
                if isinstance(device, int)
                else self._ctx._stable_ref("parameter", parameter, locator=None)
            )
            macros_payload.append(
                {
                    "index": macro_index,
                    "name": str(getattr(parameter, "name", "")),
                    "value": float(parameter.value),
                    "min": float(getattr(parameter, "min", 0.0)),
                    "max": float(getattr(parameter, "max", 1.0)),
                    "stable_ref": stable_ref,
                }
            )
        return {"track": self._ctx._track_field(track), "device": device, "macros": macros_payload}

    def device_macro_set(
        self,
        track: int,
        device: int | tuple[int, ...],
        macro_index: int,
        value: float,
    ) -> dict[str, Any]:
        target_device = self._ctx._device_at(track, device)
        self._require_rack_device(target_device)
        parameters = list(getattr(target_device, "parameters", []))
        macro_positions = self._macro_positions(target_device)

        if macro_index < 0 or macro_index >= len(macro_positions):
            raise _invalid_argument(
                message=f"macro_index out of range: {macro_index}",
                hint=(
                    f"Use a macro_index in 0..{max(len(macro_positions) - 1, 0)} "
                    "(see 'device macro list')."
                ),
            )
        parameter = parameters[macro_positions[macro_index]]
        minimum = float(getattr(parameter, "min", 0.0))
        maximum = float(getattr(parameter, "max", 1.0))
        if value < minimum or value > maximum:
            raise _invalid_argument(
                message=f"value {value} is outside macro range [{minimum}, {maximum}]",
                hint="Use a value within the macro's min/max (see 'device macro list').",
            )
        parameter.value = float(value)
        return {
            "track": self._ctx._track_field(track),
            "device": device,
            "macro_index": macro_index,
            "name": str(getattr(parameter, "name", "")),
            "value": float(parameter.value),
        }
