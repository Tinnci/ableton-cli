"""Extra arrangement clip CLI commands: duplicate, active, and warp markers."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import typer

from ._arrangement_specs import ArrangementCommandSpec
from ._validation import (
    require_non_negative,
    require_non_negative_float,
    require_track_index,
)

_CLIP_INDEX_HINT = "Use a valid arrangement clip index from 'arrangement clip list'."

CLIP_DUPLICATE_SPEC = ArrangementCommandSpec(
    command_name="arrangement clip duplicate",
    client_method="arrangement_clip_duplicate",
)
CLIP_ACTIVE_GET_SPEC = ArrangementCommandSpec(
    command_name="arrangement clip active get",
    client_method="arrangement_clip_active_get",
)
CLIP_ACTIVE_SET_SPEC = ArrangementCommandSpec(
    command_name="arrangement clip active set",
    client_method="arrangement_clip_active_set",
)
CLIP_WARP_MARKER_LIST_SPEC = ArrangementCommandSpec(
    command_name="arrangement clip warp-marker list",
    client_method="arrangement_clip_warp_marker_list",
)
CLIP_WARP_MARKER_ADD_SPEC = ArrangementCommandSpec(
    command_name="arrangement clip warp-marker add",
    client_method="arrangement_clip_warp_marker_add",
)
CLIP_WARP_MARKER_MOVE_SPEC = ArrangementCommandSpec(
    command_name="arrangement clip warp-marker move",
    client_method="arrangement_clip_warp_marker_move",
)
CLIP_WARP_MARKER_REMOVE_SPEC = ArrangementCommandSpec(
    command_name="arrangement clip warp-marker remove",
    client_method="arrangement_clip_warp_marker_remove",
)


def _track_and_index(track: int, index: int) -> dict[str, object]:
    return {
        "track": require_track_index(track),
        "index": require_non_negative("index", index, hint=_CLIP_INDEX_HINT),
    }


def register_commands(
    clip_app: typer.Typer,
    *,
    run_client_command_spec: Callable[..., None],
) -> None:
    active_app = typer.Typer(help="Arrangement clip active/mute commands", no_args_is_help=True)
    warp_marker_app = typer.Typer(
        help="Arrangement clip warp marker commands", no_args_is_help=True
    )

    @clip_app.command("duplicate")
    def arrangement_clip_duplicate(
        ctx: typer.Context,
        track: Annotated[int, typer.Argument(help="0-based track index")],
        index: Annotated[int, typer.Argument(help="0-based arrangement clip index")],
        start: Annotated[
            float, typer.Option("--start", help="Destination start beat in Arrangement View")
        ],
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=CLIP_DUPLICATE_SPEC,
            args={"track": track, "index": index, "start_time": start},
            method_kwargs=lambda: {
                **_track_and_index(track, index),
                "start_time": require_non_negative_float(
                    "start", start, hint="Use a non-negative destination beat."
                ),
            },
        )

    @active_app.command("get")
    def arrangement_clip_active_get(
        ctx: typer.Context,
        track: Annotated[int, typer.Argument(help="0-based track index")],
        index: Annotated[int, typer.Argument(help="0-based arrangement clip index")],
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=CLIP_ACTIVE_GET_SPEC,
            args={"track": track, "index": index},
            method_kwargs=lambda: _track_and_index(track, index),
        )

    @active_app.command("set")
    def arrangement_clip_active_set(
        ctx: typer.Context,
        track: Annotated[int, typer.Argument(help="0-based track index")],
        index: Annotated[int, typer.Argument(help="0-based arrangement clip index")],
        value: Annotated[bool, typer.Argument(help="Active state (true=unmuted, false=muted)")],
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=CLIP_ACTIVE_SET_SPEC,
            args={"track": track, "index": index, "value": value},
            method_kwargs=lambda: {**_track_and_index(track, index), "value": value},
        )

    @warp_marker_app.command("list")
    def arrangement_clip_warp_marker_list(
        ctx: typer.Context,
        track: Annotated[int, typer.Argument(help="0-based track index")],
        index: Annotated[int, typer.Argument(help="0-based arrangement clip index")],
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=CLIP_WARP_MARKER_LIST_SPEC,
            args={"track": track, "index": index},
            method_kwargs=lambda: _track_and_index(track, index),
        )

    @warp_marker_app.command("add")
    def arrangement_clip_warp_marker_add(
        ctx: typer.Context,
        track: Annotated[int, typer.Argument(help="0-based track index")],
        index: Annotated[int, typer.Argument(help="0-based arrangement clip index")],
        beat_time: Annotated[float, typer.Option("--beat-time", help="Warp marker beat time")],
        sample_time: Annotated[
            float | None, typer.Option("--sample-time", help="Optional sample time in seconds")
        ] = None,
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=CLIP_WARP_MARKER_ADD_SPEC,
            args={
                "track": track,
                "index": index,
                "beat_time": beat_time,
                "sample_time": sample_time,
            },
            method_kwargs=lambda: {
                **_track_and_index(track, index),
                "beat_time": beat_time,
                "sample_time": sample_time,
            },
        )

    @warp_marker_app.command("move")
    def arrangement_clip_warp_marker_move(
        ctx: typer.Context,
        track: Annotated[int, typer.Argument(help="0-based track index")],
        index: Annotated[int, typer.Argument(help="0-based arrangement clip index")],
        beat_time: Annotated[float, typer.Option("--beat-time", help="Existing marker beat time")],
        distance: Annotated[float, typer.Option("--distance", help="Delta beats to move")],
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=CLIP_WARP_MARKER_MOVE_SPEC,
            args={"track": track, "index": index, "beat_time": beat_time, "distance": distance},
            method_kwargs=lambda: {
                **_track_and_index(track, index),
                "beat_time": beat_time,
                "distance": distance,
            },
        )

    @warp_marker_app.command("remove")
    def arrangement_clip_warp_marker_remove(
        ctx: typer.Context,
        track: Annotated[int, typer.Argument(help="0-based track index")],
        index: Annotated[int, typer.Argument(help="0-based arrangement clip index")],
        beat_time: Annotated[float, typer.Option("--beat-time", help="Marker beat time to remove")],
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=CLIP_WARP_MARKER_REMOVE_SPEC,
            args={"track": track, "index": index, "beat_time": beat_time},
            method_kwargs=lambda: {**_track_and_index(track, index), "beat_time": beat_time},
        )

    clip_app.add_typer(active_app, name="active")
    clip_app.add_typer(warp_marker_app, name="warp-marker")
