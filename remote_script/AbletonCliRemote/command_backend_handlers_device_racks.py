from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .command_backend_contract import CommandBackend
from .command_backend_validators import (
    _as_int,
    _chain_ref,
    _device_chain_mixer_set_args,
    _device_macro_set_args,
    _device_ref_args,
    _track_index,
    _volume,
)

Handler = Callable[[CommandBackend, dict[str, Any]], dict[str, Any]]


def _handle_device_chains_list(backend: CommandBackend, args: dict[str, Any]) -> dict[str, Any]:
    track_ref, device_ref = _device_ref_args(args)
    track = backend.resolve_device_track_ref(track_ref)
    device = backend.resolve_device_ref(track, device_ref)
    return backend.device_chains_list(track, device)


def _handle_device_chain_mixer_set(backend: CommandBackend, args: dict[str, Any]) -> dict[str, Any]:
    track_ref, device_ref, chain_ref, volume, panning, mute, solo = _device_chain_mixer_set_args(
        args
    )
    track = backend.resolve_device_track_ref(track_ref)
    device = backend.resolve_device_ref(track, device_ref)
    return backend.device_chain_mixer_set(
        track,
        device,
        chain_ref,
        volume=volume,
        panning=panning,
        mute=mute,
        solo=solo,
    )


def _handle_device_macro_list(backend: CommandBackend, args: dict[str, Any]) -> dict[str, Any]:
    track_ref, device_ref = _device_ref_args(args)
    track = backend.resolve_device_track_ref(track_ref)
    device = backend.resolve_device_ref(track, device_ref)
    return backend.device_macro_list(track, device)


def _handle_device_macro_set(backend: CommandBackend, args: dict[str, Any]) -> dict[str, Any]:
    track_ref, device_ref, macro_index, value = _device_macro_set_args(args)
    track = backend.resolve_device_track_ref(track_ref)
    device = backend.resolve_device_ref(track, device_ref)
    return backend.device_macro_set(track, device, macro_index, value)


def _handle_device_chain_send_set(backend: CommandBackend, args: dict[str, Any]) -> dict[str, Any]:
    track_ref, device_ref = _device_ref_args(args)
    chain_ref = _chain_ref(args.get("chain_ref"))
    send = _track_index("send", args.get("send"))
    value = _volume(args.get("value"))
    track = backend.resolve_device_track_ref(track_ref)
    device = backend.resolve_device_ref(track, device_ref)
    return backend.device_chain_send_set(track, device, chain_ref, send, value)


def _handle_device_chain_choke_group_set(
    backend: CommandBackend, args: dict[str, Any]
) -> dict[str, Any]:
    track_ref, device_ref = _device_ref_args(args)
    chain_ref = _chain_ref(args.get("chain_ref"))
    group = _as_int("group", args.get("group"))
    track = backend.resolve_device_track_ref(track_ref)
    device = backend.resolve_device_ref(track, device_ref)
    return backend.device_chain_choke_group_set(track, device, chain_ref, group)


DEVICE_RACKS_HANDLERS: dict[str, Handler] = {
    "device_chains_list": _handle_device_chains_list,
    "device_chain_mixer_set": _handle_device_chain_mixer_set,
    "device_chain_send_set": _handle_device_chain_send_set,
    "device_chain_choke_group_set": _handle_device_chain_choke_group_set,
    "device_macro_list": _handle_device_macro_list,
    "device_macro_set": _handle_device_macro_set,
}
