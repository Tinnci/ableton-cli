from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from ..errors import read_only_violation
from ..macos_ui import collect_and_save_ui, export_audio_ui, open_live_set, save_live_set_ui
from ..music_theory import root_pitch_class
from ..runtime import execute_command, get_client, get_runtime
from ._client_command_runner import CommandSpec
from ._client_command_runner import run_client_command as run_client_command_shared
from ._client_command_runner import run_client_command_spec as run_client_command_spec_shared
from ._validation import invalid_argument, require_non_empty_string, require_positive_float

song_app = typer.Typer(help="Song and session information", no_args_is_help=True)
song_export_app = typer.Typer(help="Song export commands", no_args_is_help=True)
song_scale_app = typer.Typer(help="Song scale commands", no_args_is_help=True)


SongCommandSpec = CommandSpec


SONG_INFO_SPEC = SongCommandSpec(
    command_name="song info",
    client_method="song_info",
)
SONG_NEW_SPEC = SongCommandSpec(
    command_name="song new",
    client_method="song_new",
)
SONG_UNDO_SPEC = SongCommandSpec(
    command_name="song undo",
    client_method="song_undo",
)
SONG_REDO_SPEC = SongCommandSpec(
    command_name="song redo",
    client_method="song_redo",
)
SONG_SAVE_SPEC = SongCommandSpec(
    command_name="song save",
    client_method="song_save",
)
SONG_SCALE_GET_SPEC = SongCommandSpec(
    command_name="song scale get",
    client_method="song_scale_get",
)
SONG_SCALE_SET_SPEC = SongCommandSpec(
    command_name="song scale set",
    client_method="song_scale_set",
)
SONG_EXPORT_AUDIO_SPEC = SongCommandSpec(
    command_name="song export audio",
    client_method="song_export_audio",
)


def run_client_command(
    ctx: typer.Context,
    *,
    command_name: str,
    args: dict[str, object],
    fn: Callable[[object], dict[str, object]],
) -> None:
    run_client_command_shared(
        ctx,
        command_name=command_name,
        args=args,
        fn=fn,
        get_client_fn=get_client,
        execute_command_fn=execute_command,
    )


def run_client_command_spec(
    ctx: typer.Context,
    *,
    spec: SongCommandSpec,
    args: dict[str, object],
    method_kwargs: dict[str, object] | Callable[[], dict[str, object]] | None = None,
) -> None:
    run_client_command_spec_shared(
        ctx,
        spec=spec,
        args=args,
        method_kwargs=method_kwargs,
        get_client_fn=get_client,
        execute_command_fn=execute_command,
    )


@song_app.command("info")
def song_info(ctx: typer.Context) -> None:
    run_client_command_spec(
        ctx,
        spec=SONG_INFO_SPEC,
        args={},
    )


@song_app.command("new")
def song_new(ctx: typer.Context) -> None:
    run_client_command_spec(
        ctx,
        spec=SONG_NEW_SPEC,
        args={},
    )


@song_app.command("undo")
def song_undo(ctx: typer.Context) -> None:
    run_client_command_spec(
        ctx,
        spec=SONG_UNDO_SPEC,
        args={},
    )


@song_app.command("redo")
def song_redo(ctx: typer.Context) -> None:
    run_client_command_spec(
        ctx,
        spec=SONG_REDO_SPEC,
        args={},
    )


@song_app.command("save")
def song_save(
    ctx: typer.Context,
    path: Annotated[
        str | None,
        typer.Option(
            "--path",
            help="Destination .als path (optional when --via-ui saves the active Set in place)",
        ),
    ] = None,
    via_ui: Annotated[
        bool,
        typer.Option(
            "--via-ui",
            help=(
                "Trigger Ableton Live's File menu via macOS UI automation (requires Accessibility)"
            ),
        ),
    ] = False,
) -> None:
    if via_ui:
        command = "song save"

        def _run_ui() -> dict[str, object]:
            if get_runtime(ctx).read_only:
                raise read_only_violation(command)
            target = (
                None
                if path is None
                else Path(
                    require_non_empty_string(
                        "path",
                        path,
                        hint="Pass a non-empty --path or omit --path to save in place.",
                    )
                )
            )
            return save_live_set_ui(target)

        execute_command(
            ctx,
            command=command,
            args={"path": path, "via_ui": True},
            action=_run_ui,
        )
        return

    def _method_kwargs() -> dict[str, object]:
        if path is None:
            raise invalid_argument(
                message="--path is required unless --via-ui is set",
                hint=(
                    "Pass --path for the Remote Script API, or --via-ui on macOS to save in place."
                ),
            )
        valid_path = require_non_empty_string(
            "path",
            path,
            hint="Pass a non-empty --path for the destination .als file.",
        )
        return {"path": valid_path}

    run_client_command_spec(
        ctx,
        spec=SONG_SAVE_SPEC,
        args={"path": path, "via_ui": False},
        method_kwargs=_method_kwargs,
    )


@song_app.command("collect-and-save")
def song_collect_and_save(ctx: typer.Context) -> None:
    """Trigger File -> Collect All and Save via macOS UI automation."""
    command = "song collect-and-save"

    def _run() -> dict[str, object]:
        if get_runtime(ctx).read_only:
            raise read_only_violation(command)
        return collect_and_save_ui()

    execute_command(ctx, command=command, args={}, action=_run)


@song_app.command("open")
def song_open(
    ctx: typer.Context,
    path: Annotated[Path, typer.Argument(help="Path to an existing Ableton Live Set (.als)")],
    app_name: Annotated[
        str | None,
        typer.Option("--app", help="Optional macOS application name or .app bundle path"),
    ] = None,
) -> None:
    """Open an .als Live Set in Ableton Live (macOS)."""
    command = "song open"

    def _run() -> dict[str, object]:
        if get_runtime(ctx).read_only:
            raise read_only_violation(command)
        return open_live_set(path, app_name=app_name)

    execute_command(ctx, command=command, args={"path": str(path), "app": app_name}, action=_run)


@song_export_app.command("audio")
def song_export_audio(
    ctx: typer.Context,
    path: Annotated[str, typer.Option("--path", help="Destination audio path (for example .wav)")],
    via_ui: Annotated[
        bool,
        typer.Option(
            "--via-ui",
            help="Drive Live's Export Audio/Video menu via macOS UI automation",
        ),
    ] = False,
    timeout_seconds: Annotated[
        float,
        typer.Option(
            "--timeout-seconds",
            help="Maximum seconds to wait for --via-ui audio render to complete",
        ),
    ] = 180.0,
) -> None:
    if via_ui:
        command = "song export audio"

        def _run_ui() -> dict[str, object]:
            if get_runtime(ctx).read_only:
                raise read_only_violation(command)
            valid_path = require_non_empty_string(
                "path",
                path,
                hint="Pass a non-empty --path for exported audio.",
            )
            valid_timeout = require_positive_float(
                "timeout_seconds",
                timeout_seconds,
                hint="Pass a positive --timeout-seconds value.",
            )
            return export_audio_ui(Path(valid_path), timeout_seconds=valid_timeout)

        execute_command(
            ctx,
            command=command,
            args={"path": path, "via_ui": True, "timeout_seconds": timeout_seconds},
            action=_run_ui,
        )
        return

    def _method_kwargs() -> dict[str, object]:
        valid_path = require_non_empty_string(
            "path",
            path,
            hint="Pass a non-empty --path for exported audio.",
        )
        return {"path": valid_path}

    run_client_command_spec(
        ctx,
        spec=SONG_EXPORT_AUDIO_SPEC,
        args={"path": path, "via_ui": False},
        method_kwargs=_method_kwargs,
    )


def _parse_root_note(root: str) -> int:
    stripped = root.strip()
    if stripped.lstrip("-").isdigit():
        value = int(stripped)
        if not 0 <= value <= 11:
            raise invalid_argument(
                message=f"root must be 0..11 or a note name, got {root}",
                hint="Use a pitch class 0..11 (0 = C) or a note name such as C, F#, Bb.",
            )
        return value
    try:
        return root_pitch_class(stripped)
    except ValueError as exc:
        raise invalid_argument(
            message=f"Unknown root note: {root}",
            hint="Use a pitch class 0..11 (0 = C) or a note name such as C, F#, Bb.",
        ) from exc


@song_scale_app.command("get")
def song_scale_get(ctx: typer.Context) -> None:
    """Read the Set's root note, scale name and Scale Mode."""
    run_client_command_spec(ctx, spec=SONG_SCALE_GET_SPEC, args={})


@song_scale_app.command("set")
def song_scale_set(
    ctx: typer.Context,
    root: Annotated[
        str | None, typer.Option("--root", help="Root note: 0..11 or a name like C, F#, Bb")
    ] = None,
    name: Annotated[
        str | None, typer.Option("--name", help="Scale name as shown in Live, e.g. Minor")
    ] = None,
    mode: Annotated[
        bool | None, typer.Option("--mode/--no-mode", help="Turn Scale Mode on or off")
    ] = None,
) -> None:
    """Change the Set's scale, which scale-aware devices such as Auto Shift can follow."""

    def _method_kwargs() -> dict[str, object]:
        if root is None and name is None and mode is None:
            raise invalid_argument(
                message="song scale set requires at least one of --root, --name, --mode",
                hint="Pass the scale fields to change.",
            )
        scale_name = (
            None
            if name is None
            else require_non_empty_string("name", name, hint="Pass a non-empty scale name.")
        )
        return {
            "root_note": None if root is None else _parse_root_note(root),
            "scale_name": scale_name,
            "scale_mode": mode,
        }

    run_client_command_spec(
        ctx,
        spec=SONG_SCALE_SET_SPEC,
        args={"root": root, "name": name, "mode": mode},
        method_kwargs=_method_kwargs,
    )


song_app.add_typer(song_export_app, name="export")
song_app.add_typer(song_scale_app, name="scale")


def register(app: typer.Typer) -> None:
    app.add_typer(song_app, name="song")
