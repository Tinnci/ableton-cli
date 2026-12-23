"""Arrangement locator (cue point) CLI commands."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import typer

from ._arrangement_specs import ArrangementCommandSpec
from ._validation import (
    invalid_argument,
    require_non_empty_string,
    require_non_negative,
    require_non_negative_float,
)

LOCATOR_LIST_SPEC = ArrangementCommandSpec(
    command_name="arrangement locator list",
    client_method="arrangement_locator_list",
)
LOCATOR_ADD_SPEC = ArrangementCommandSpec(
    command_name="arrangement locator add",
    client_method="arrangement_locator_add",
)
LOCATOR_JUMP_SPEC = ArrangementCommandSpec(
    command_name="arrangement locator jump",
    client_method="arrangement_locator_jump",
)
LOCATOR_DELETE_SPEC = ArrangementCommandSpec(
    command_name="arrangement locator delete",
    client_method="arrangement_locator_delete",
)


def _selector_kwargs(index: int | None, name: str | None) -> dict[str, object]:
    if (index is None) == (name is None):
        raise invalid_argument(
            message="Pass exactly one of --index or --name to select a locator",
            hint="Use either --index or --name.",
        )
    valid_index = (
        None
        if index is None
        else require_non_negative(
            "index", index, hint="Use a valid index from 'arrangement locator list'."
        )
    )
    valid_name = (
        None
        if name is None
        else require_non_empty_string("name", name, hint="Pass a non-empty locator name.")
    )
    return {"index": valid_index, "name": valid_name}


def register_commands(
    locator_app: typer.Typer,
    *,
    run_client_command_spec: Callable[..., None],
) -> None:
    @locator_app.command("list")
    def arrangement_locator_list(ctx: typer.Context) -> None:
        run_client_command_spec(ctx, spec=LOCATOR_LIST_SPEC, args={})

    @locator_app.command("add")
    def arrangement_locator_add(
        ctx: typer.Context,
        time: Annotated[float, typer.Argument(help="Beat position for the new locator (>= 0)")],
        name: Annotated[str | None, typer.Option("--name", help="Optional locator name")] = None,
    ) -> None:
        def _method_kwargs() -> dict[str, object]:
            valid_time = require_non_negative_float(
                "time", time, hint="Use a non-negative beat position."
            )
            valid_name = (
                None
                if name is None
                else require_non_empty_string("name", name, hint="Pass a non-empty locator name.")
            )
            return {"time": valid_time, "name": valid_name}

        run_client_command_spec(
            ctx,
            spec=LOCATOR_ADD_SPEC,
            args={"time": time, "name": name},
            method_kwargs=_method_kwargs,
        )

    @locator_app.command("jump")
    def arrangement_locator_jump(
        ctx: typer.Context,
        index: Annotated[int | None, typer.Option("--index", help="0-based locator index")] = None,
        name: Annotated[str | None, typer.Option("--name", help="Exact locator name")] = None,
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=LOCATOR_JUMP_SPEC,
            args={"index": index, "name": name},
            method_kwargs=lambda: _selector_kwargs(index, name),
        )

    @locator_app.command("delete")
    def arrangement_locator_delete(
        ctx: typer.Context,
        index: Annotated[int | None, typer.Option("--index", help="0-based locator index")] = None,
        name: Annotated[str | None, typer.Option("--name", help="Exact locator name")] = None,
    ) -> None:
        run_client_command_spec(
            ctx,
            spec=LOCATOR_DELETE_SPEC,
            args={"index": index, "name": name},
            method_kwargs=lambda: _selector_kwargs(index, name),
        )
