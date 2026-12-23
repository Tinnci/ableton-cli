"""Transport metronome, arrangement loop, and time-signature CLI commands."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import typer

from ._client_command_runner import CommandSpec
from ._validation import invalid_argument, require_non_negative_float, require_positive_float

_VALID_SIGNATURE_DENOMINATORS = frozenset({1, 2, 4, 8, 16})

TRANSPORT_METRONOME_GET_SPEC = CommandSpec(
    command_name="transport metronome get",
    client_method="transport_metronome_get",
)
TRANSPORT_METRONOME_SET_SPEC = CommandSpec(
    command_name="transport metronome set",
    client_method="transport_metronome_set",
)
TRANSPORT_LOOP_GET_SPEC = CommandSpec(
    command_name="transport loop get",
    client_method="transport_loop_get",
)
TRANSPORT_LOOP_SET_SPEC = CommandSpec(
    command_name="transport loop set",
    client_method="transport_loop_set",
)
TRANSPORT_SIGNATURE_GET_SPEC = CommandSpec(
    command_name="transport signature get",
    client_method="transport_signature_get",
)
TRANSPORT_SIGNATURE_SET_SPEC = CommandSpec(
    command_name="transport signature set",
    client_method="transport_signature_set",
)


def register_transport_control_commands(
    transport_app: typer.Typer,
    *,
    run_client_command_spec: Callable[..., None],
) -> None:
    metronome_app = typer.Typer(help="Metronome controls", no_args_is_help=True)
    loop_app = typer.Typer(help="Arrangement loop brace controls", no_args_is_help=True)
    signature_app = typer.Typer(help="Time signature controls", no_args_is_help=True)

    @metronome_app.command("get")
    def metronome_get(ctx: typer.Context) -> None:
        run_client_command_spec(ctx, spec=TRANSPORT_METRONOME_GET_SPEC, args={})

    @metronome_app.command("set")
    def metronome_set(
        ctx: typer.Context,
        value: Annotated[bool, typer.Argument(help="Metronome enabled state (true or false)")],
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=TRANSPORT_METRONOME_SET_SPEC,
            args={"value": value},
            method_kwargs={"value": value},
        )

    @loop_app.command("get")
    def loop_get(ctx: typer.Context) -> None:
        run_client_command_spec(ctx, spec=TRANSPORT_LOOP_GET_SPEC, args={})

    @loop_app.command("set")
    def loop_set(
        ctx: typer.Context,
        enabled: Annotated[
            bool | None,
            typer.Option("--enabled/--no-enabled", help="Enable or disable the loop brace"),
        ] = None,
        start: Annotated[
            float | None,
            typer.Option("--start", help="Loop start beat (>= 0)"),
        ] = None,
        length: Annotated[
            float | None,
            typer.Option("--length", help="Loop length in beats (> 0)"),
        ] = None,
    ) -> None:
        def _method_kwargs() -> dict[str, object]:
            if enabled is None and start is None and length is None:
                raise invalid_argument(
                    message=(
                        "transport loop set requires at least one of --enabled, --start, --length"
                    ),
                    hint="Pass one or more loop properties to update.",
                )
            valid_start = (
                None
                if start is None
                else require_non_negative_float(
                    "start", start, hint="Use a non-negative beat position for loop start."
                )
            )
            valid_length = (
                None
                if length is None
                else require_positive_float(
                    "length", length, hint="Use a positive beat length for the loop brace."
                )
            )
            return {"enabled": enabled, "start": valid_start, "length": valid_length}

        run_client_command_spec(
            ctx,
            spec=TRANSPORT_LOOP_SET_SPEC,
            args={"enabled": enabled, "start": start, "length": length},
            method_kwargs=_method_kwargs,
        )

    @signature_app.command("get")
    def signature_get(ctx: typer.Context) -> None:
        run_client_command_spec(ctx, spec=TRANSPORT_SIGNATURE_GET_SPEC, args={})

    @signature_app.command("set")
    def signature_set(
        ctx: typer.Context,
        numerator: Annotated[int, typer.Argument(help="Time signature numerator (1-99)")],
        denominator: Annotated[
            int, typer.Argument(help="Time signature denominator (1, 2, 4, 8, or 16)")
        ],
    ) -> None:
        def _method_kwargs() -> dict[str, object]:
            if not 1 <= numerator <= 99:
                raise invalid_argument(
                    message=f"numerator must be between 1 and 99, got {numerator}",
                    hint="Use a time-signature numerator in 1..99.",
                )
            if denominator not in _VALID_SIGNATURE_DENOMINATORS:
                raise invalid_argument(
                    message=f"denominator must be one of 1, 2, 4, 8, 16, got {denominator}",
                    hint="Use a valid time-signature denominator (1, 2, 4, 8, or 16).",
                )
            return {"numerator": numerator, "denominator": denominator}

        run_client_command_spec(
            ctx,
            spec=TRANSPORT_SIGNATURE_SET_SPEC,
            args={"numerator": numerator, "denominator": denominator},
            method_kwargs=_method_kwargs,
        )

    transport_app.add_typer(metronome_app, name="metronome")
    transport_app.add_typer(loop_app, name="loop")
    transport_app.add_typer(signature_app, name="signature")
