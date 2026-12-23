"""Rack chain mixer commands under ``device chains``.

This module deliberately omits ``from __future__ import annotations`` so
``Annotated`` argument types built from per-facet metadata evaluate eagerly
when Typer inspects command signatures (same pattern as ``_track_facets.py``).
"""

from collections.abc import Callable
from typing import Annotated, Any

import typer

from ..refs import (
    ChainIndexOption,
    ChainNameOption,
    ChainNoteOption,
    DeviceIndexOption,
    DeviceNameOption,
    DeviceQueryOption,
    DeviceStableRefOption,
    MainTrackOption,
    ReturnTrackIndexOption,
    ReturnTrackNameOption,
    SelectedDeviceOption,
    SelectedTrackOption,
    TrackIndexOption,
    TrackNameOption,
    TrackQueryOption,
    TrackStableRefOption,
    build_chain_ref,
    build_device_ref,
    build_device_track_ref,
)
from ._client_command_runner import CommandSpec
from ._validation import (
    invalid_argument,
    require_pan_value,
    require_send_index,
    require_volume_value,
)

DEVICE_CHAIN_VOLUME_SET_SPEC = CommandSpec(
    command_name="device chains volume set",
    client_method="device_chain_mixer_set",
)
DEVICE_CHAIN_PANNING_SET_SPEC = CommandSpec(
    command_name="device chains panning set",
    client_method="device_chain_mixer_set",
)
DEVICE_CHAIN_MUTE_SET_SPEC = CommandSpec(
    command_name="device chains mute set",
    client_method="device_chain_mixer_set",
)
DEVICE_CHAIN_SOLO_SET_SPEC = CommandSpec(
    command_name="device chains solo set",
    client_method="device_chain_mixer_set",
)
DEVICE_CHAIN_SEND_SET_SPEC = CommandSpec(
    command_name="device chains send set",
    client_method="device_chain_send_set",
)
DEVICE_CHAIN_CHOKE_GROUP_SET_SPEC = CommandSpec(
    command_name="device chains choke-group set",
    client_method="device_chain_choke_group_set",
)


def _require_choke_group(group: int) -> int:
    if group < 0 or group > 16:
        raise invalid_argument(
            message=f"choke group must be between 0 and 16, got {group}",
            hint="Use 0 for None or 1..16 for a Drum Rack choke group.",
        )
    return group


def _register_chain_mixer_set(
    parent_app: typer.Typer,
    *,
    spec: CommandSpec,
    field: str,
    value_type: Any,
    value_help: str,
    validator: Callable[[Any], Any] | None,
    run_client_command_spec: Callable[..., None],
) -> None:
    @parent_app.command("set")
    def _set(
        ctx: typer.Context,
        value: Annotated[value_type, typer.Argument(help=value_help)],
        track_index: TrackIndexOption = None,
        track_name: TrackNameOption = None,
        selected_track: SelectedTrackOption = False,
        track_query: TrackQueryOption = None,
        track_ref: TrackStableRefOption = None,
        return_track_index: ReturnTrackIndexOption = None,
        return_track_name: ReturnTrackNameOption = None,
        main: MainTrackOption = False,
        device_index: DeviceIndexOption = None,
        device_name: DeviceNameOption = None,
        selected_device: SelectedDeviceOption = False,
        device_query: DeviceQueryOption = None,
        device_ref: DeviceStableRefOption = None,
        chain_index: ChainIndexOption = None,
        chain_name: ChainNameOption = None,
        note: ChainNoteOption = None,
    ) -> None:
        def _resolved() -> dict[str, object]:
            validated = validator(value) if validator is not None else value
            return {
                "track_ref": build_device_track_ref(
                    track_index=track_index,
                    track_name=track_name,
                    selected_track=selected_track,
                    track_query=track_query,
                    track_ref=track_ref,
                    return_track_index=return_track_index,
                    return_track_name=return_track_name,
                    main=main,
                ),
                "device_ref": build_device_ref(
                    device_index=device_index,
                    device_name=device_name,
                    selected_device=selected_device,
                    device_query=device_query,
                    device_ref=device_ref,
                ),
                "chain_ref": build_chain_ref(
                    chain_index=chain_index,
                    chain_name=chain_name,
                    note=note,
                ),
                field: validated,
            }

        run_client_command_spec(
            ctx,
            spec=spec,
            args={"track_ref": None, "device_ref": None, "chain_ref": None, field: value},
            method_kwargs=_resolved,
            resolved_args=_resolved,
        )


def _register_chain_send_set(
    parent_app: typer.Typer,
    *,
    run_client_command_spec: Callable[..., None],
) -> None:
    @parent_app.command("set")
    def _set(
        ctx: typer.Context,
        send: Annotated[int, typer.Argument(help="0-based chain send index")],
        value: Annotated[float, typer.Argument(help="Target chain send level (0.0-1.0)")],
        track_index: TrackIndexOption = None,
        track_name: TrackNameOption = None,
        selected_track: SelectedTrackOption = False,
        track_query: TrackQueryOption = None,
        track_ref: TrackStableRefOption = None,
        return_track_index: ReturnTrackIndexOption = None,
        return_track_name: ReturnTrackNameOption = None,
        main: MainTrackOption = False,
        device_index: DeviceIndexOption = None,
        device_name: DeviceNameOption = None,
        selected_device: SelectedDeviceOption = False,
        device_query: DeviceQueryOption = None,
        device_ref: DeviceStableRefOption = None,
        chain_index: ChainIndexOption = None,
        chain_name: ChainNameOption = None,
        note: ChainNoteOption = None,
    ) -> None:
        def _resolved() -> dict[str, object]:
            return {
                "track_ref": build_device_track_ref(
                    track_index=track_index,
                    track_name=track_name,
                    selected_track=selected_track,
                    track_query=track_query,
                    track_ref=track_ref,
                    return_track_index=return_track_index,
                    return_track_name=return_track_name,
                    main=main,
                ),
                "device_ref": build_device_ref(
                    device_index=device_index,
                    device_name=device_name,
                    selected_device=selected_device,
                    device_query=device_query,
                    device_ref=device_ref,
                ),
                "chain_ref": build_chain_ref(
                    chain_index=chain_index,
                    chain_name=chain_name,
                    note=note,
                ),
                "send": require_send_index(send),
                "value": require_volume_value(value),
            }

        run_client_command_spec(
            ctx,
            spec=DEVICE_CHAIN_SEND_SET_SPEC,
            args={
                "track_ref": None,
                "device_ref": None,
                "chain_ref": None,
                "send": send,
                "value": value,
            },
            method_kwargs=_resolved,
            resolved_args=_resolved,
        )


def register_chain_mixer_commands(
    chains_app: typer.Typer,
    *,
    run_client_command_spec: Callable[..., None],
) -> None:
    subgroups: tuple[
        tuple[str, str, CommandSpec, str, Any, str, Callable[[Any], Any] | None], ...
    ] = (
        (
            "volume",
            "Rack chain volume commands",
            DEVICE_CHAIN_VOLUME_SET_SPEC,
            "volume",
            float,
            "Target chain volume (0.0-1.0)",
            require_volume_value,
        ),
        (
            "panning",
            "Rack chain panning commands",
            DEVICE_CHAIN_PANNING_SET_SPEC,
            "panning",
            float,
            "Target chain panning (-1.0 to 1.0)",
            require_pan_value,
        ),
        (
            "mute",
            "Rack chain mute commands",
            DEVICE_CHAIN_MUTE_SET_SPEC,
            "mute",
            bool,
            "Mute state (true or false)",
            None,
        ),
        (
            "solo",
            "Rack chain solo commands",
            DEVICE_CHAIN_SOLO_SET_SPEC,
            "solo",
            bool,
            "Solo state (true or false)",
            None,
        ),
        (
            "choke-group",
            "Drum Rack chain choke-group commands",
            DEVICE_CHAIN_CHOKE_GROUP_SET_SPEC,
            "group",
            int,
            "Choke group (0=None, 1-16)",
            _require_choke_group,
        ),
    )
    for name, help_text, spec, field, value_type, value_help, validator in subgroups:
        sub_app = typer.Typer(help=help_text, no_args_is_help=True)
        _register_chain_mixer_set(
            sub_app,
            spec=spec,
            field=field,
            value_type=value_type,
            value_help=value_help,
            validator=validator,
            run_client_command_spec=run_client_command_spec,
        )
        chains_app.add_typer(sub_app, name=name)

    send_app = typer.Typer(help="Rack chain send commands", no_args_is_help=True)
    _register_chain_send_set(send_app, run_client_command_spec=run_client_command_spec)
    chains_app.add_typer(send_app, name="send")
