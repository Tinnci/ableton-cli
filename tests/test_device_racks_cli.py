from __future__ import annotations

import json


def _ref_index(ref) -> int:  # noqa: ANN001
    if ref["mode"] != "index":
        raise AssertionError(f"unexpected ref mode: {ref}")
    return int(ref["index"])


class _FakeDeviceRacksClient:
    def device_chains_list(self, track_ref, device_ref):  # noqa: ANN001, ANN201
        return {
            "track": _ref_index(track_ref),
            "device": _ref_index(device_ref),
            "chains": [
                {
                    "index": 0,
                    "name": "Chain 1",
                    "devices": [
                        {
                            "index": 0,
                            "name": "Utility",
                            "class_name": "AudioEffect",
                            "stable_ref": "device:9",
                        }
                    ],
                }
            ],
        }

    def device_macro_list(self, track_ref, device_ref):  # noqa: ANN001, ANN201
        return {
            "track": _ref_index(track_ref),
            "device": _ref_index(device_ref),
            "macros": [
                {
                    "index": 0,
                    "name": "Macro 1",
                    "value": 0.0,
                    "min": 0.0,
                    "max": 127.0,
                    "stable_ref": "parameter:1",
                }
            ],
        }

    def device_macro_set(self, track_ref, device_ref, macro_index, value):  # noqa: ANN001, ANN201
        return {
            "track": _ref_index(track_ref),
            "device": _ref_index(device_ref),
            "macro_index": macro_index,
            "name": "Macro 1",
            "value": value,
        }

    def device_chain_mixer_set(  # noqa: ANN001, ANN201
        self,
        track_ref,
        device_ref,
        chain_ref,
        volume=None,
        panning=None,
        mute=None,
        solo=None,
    ):
        return {
            "track": _ref_index(track_ref),
            "device": _ref_index(device_ref),
            "chain_ref": chain_ref,
            "chain_index": 0,
            "name": "Ride",
            "in_note": chain_ref.get("note"),
            "volume": 0.85 if volume is None else volume,
            "panning": 0.0 if panning is None else panning,
            "mute": False if mute is None else mute,
            "solo": False if solo is None else solo,
        }


def test_device_chains_list_calls_client_and_returns_json(runner, cli_app, monkeypatch) -> None:
    from ableton_cli.commands import device

    monkeypatch.setattr(device, "get_client", lambda ctx: _FakeDeviceRacksClient())

    result = runner.invoke(
        cli_app,
        [
            "--output",
            "json",
            "device",
            "chains",
            "list",
            "--track-index",
            "0",
            "--device-index",
            "1",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["result"]["chains"][0]["devices"][0]["name"] == "Utility"


def test_device_macro_list_calls_client(runner, cli_app, monkeypatch) -> None:
    from ableton_cli.commands import device

    monkeypatch.setattr(device, "get_client", lambda ctx: _FakeDeviceRacksClient())

    result = runner.invoke(
        cli_app,
        [
            "--output",
            "json",
            "device",
            "macro",
            "list",
            "--track-index",
            "0",
            "--device-index",
            "1",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["result"]["macros"][0]["name"] == "Macro 1"


def test_device_macro_set_calls_client_with_index_and_value(runner, cli_app, monkeypatch) -> None:
    from ableton_cli.commands import device

    monkeypatch.setattr(device, "get_client", lambda ctx: _FakeDeviceRacksClient())

    result = runner.invoke(
        cli_app,
        [
            "--output",
            "json",
            "device",
            "macro",
            "set",
            "0",
            "64.0",
            "--track-index",
            "0",
            "--device-index",
            "1",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["result"]["value"] == 64.0
    assert payload["result"]["macro_index"] == 0


def test_device_chains_list_requires_exactly_one_device_selector(
    runner, cli_app, monkeypatch
) -> None:
    from ableton_cli.commands import device

    monkeypatch.setattr(device, "get_client", lambda ctx: _FakeDeviceRacksClient())

    result = runner.invoke(
        cli_app,
        ["--output", "json", "device", "chains", "list", "--track-index", "0"],
    )

    assert result.exit_code != 0
    payload = json.loads(result.stdout)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "INVALID_ARGUMENT"


def test_device_chains_mixer_commands_call_client_and_validate(
    runner, cli_app, monkeypatch
) -> None:
    from ableton_cli.commands import device

    monkeypatch.setattr(device, "get_client", lambda ctx: _FakeDeviceRacksClient())

    pan = runner.invoke(
        cli_app,
        [
            "--output",
            "json",
            "device",
            "chains",
            "panning",
            "set",
            "--track-index",
            "0",
            "--device-index",
            "0",
            "--note",
            "51",
            "--",
            "-0.25",
        ],
    )
    vol = runner.invoke(
        cli_app,
        [
            "--output",
            "json",
            "device",
            "chains",
            "volume",
            "set",
            "0.75",
            "--track-index",
            "0",
            "--device-index",
            "0",
            "--chain-index",
            "1",
        ],
    )
    mute = runner.invoke(
        cli_app,
        [
            "--output",
            "json",
            "device",
            "chains",
            "mute",
            "set",
            "true",
            "--track-index",
            "0",
            "--device-index",
            "0",
            "--chain-name",
            "Ride",
        ],
    )
    solo = runner.invoke(
        cli_app,
        [
            "--output",
            "json",
            "device",
            "chains",
            "solo",
            "set",
            "false",
            "--track-index",
            "0",
            "--device-index",
            "0",
            "--chain-index",
            "0",
        ],
    )
    missing_chain = runner.invoke(
        cli_app,
        [
            "--output",
            "json",
            "device",
            "chains",
            "panning",
            "set",
            "0.2",
            "--track-index",
            "0",
            "--device-index",
            "0",
        ],
    )

    assert pan.exit_code == 0, pan.output
    assert json.loads(pan.stdout)["result"]["panning"] == -0.25
    assert json.loads(pan.stdout)["result"]["chain_ref"] == {"mode": "note", "note": 51}
    assert vol.exit_code == 0, vol.output
    assert json.loads(vol.stdout)["result"]["volume"] == 0.75
    assert mute.exit_code == 0, mute.output
    assert json.loads(mute.stdout)["result"]["mute"] is True
    assert solo.exit_code == 0, solo.output
    assert json.loads(solo.stdout)["result"]["solo"] is False
    assert missing_chain.exit_code == 2
    assert json.loads(missing_chain.stdout)["error"]["code"] == "INVALID_ARGUMENT"

    for bad_args in (
        [
            "--output",
            "json",
            "device",
            "chains",
            "panning",
            "set",
            "1.5",
            "--track-index",
            "0",
            "--device-index",
            "0",
            "--chain-index",
            "0",
        ],
        [
            "--output",
            "json",
            "device",
            "chains",
            "volume",
            "set",
            "--track-index",
            "0",
            "--device-index",
            "0",
            "--chain-index",
            "0",
            "--note",
            "51",
            "0.5",
        ],
    ):
        bad = runner.invoke(cli_app, bad_args)
        assert bad.exit_code == 2
        assert json.loads(bad.stdout)["error"]["code"] == "INVALID_ARGUMENT"
