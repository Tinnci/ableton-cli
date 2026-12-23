"""macOS UI automation and launcher helpers for Ableton Live file workflows.

Ableton Live's Python Remote Script API (LOM) does not expose Live Set save,
collect-and-save, or audio export operations. On macOS, this module provides
opt-in CLI-local helpers that drive Live's native File menu via System Events
(requires macOS Accessibility permission) and launch ``.als`` files with
``open``.
"""

from __future__ import annotations

import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .errors import AppError, ErrorCode, ExitCode

_LIVE_BUNDLE_ID = "com.ableton.live"
_STABILITY_POLL_INTERVAL_SECONDS = 0.25
_STABILITY_WINDOW_SECONDS = 1.5
_DEFAULT_SAVE_TIMEOUT_SECONDS = 30.0
_DEFAULT_EXPORT_TIMEOUT_SECONDS = 180.0

SubprocessRunner = Callable[..., subprocess.CompletedProcess[str]]


def _require_macos(action: str) -> None:
    if sys.platform != "darwin":
        raise AppError(
            error_code=ErrorCode.INVALID_ARGUMENT,
            message=f"{action} is only supported on macOS",
            hint="Run this UI workflow on macOS, or perform the action manually in Ableton Live.",
            exit_code=ExitCode.INVALID_ARGUMENT,
        )


def _escape_applescript(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _map_osascript_error(action: str, stderr: str) -> AppError:
    lowered = stderr.lower()
    if (
        "-1719" in stderr
        or "assistive access" in lowered
        or "not allowed to send keystrokes" in lowered
    ):
        return AppError(
            error_code=ErrorCode.UNAUTHORIZED,
            message=f"macOS Accessibility permission denied while attempting to {action}",
            hint=(
                "Grant Accessibility permission to your terminal app in macOS "
                "System Settings > Privacy & Security > Accessibility, then retry."
            ),
            exit_code=ExitCode.EXECUTION_FAILED,
            details={"stderr": stderr.strip()},
        )
    if "can't get application process" in lowered or "live is not running" in lowered:
        return AppError(
            error_code=ErrorCode.ABLETON_NOT_REACHABLE,
            message=f"Ableton Live is not running ({action})",
            hint="Launch Ableton Live with a Set open before running --via-ui commands.",
            exit_code=ExitCode.ABLETON_NOT_CONNECTED,
            details={"stderr": stderr.strip()},
        )
    return AppError(
        error_code=ErrorCode.INTERNAL_ERROR,
        message=f"macOS UI automation failed while attempting to {action}",
        hint=stderr.strip() or "Ensure Ableton Live is open and responsive, then retry.",
        exit_code=ExitCode.EXECUTION_FAILED,
        details={"stderr": stderr.strip()},
    )


def _run_applescript(
    script: str,
    *,
    action: str,
    runner: SubprocessRunner = subprocess.run,
) -> str:
    _require_macos(action)
    proc = runner(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise _map_osascript_error(action, proc.stderr or proc.stdout)
    return proc.stdout.strip()


def _updated_file_size(target: Path, previous_mtime_ns: int | None) -> int | None:
    if not target.exists():
        return None
    stat = target.stat()
    if stat.st_size <= 0:
        return None
    if previous_mtime_ns is not None and stat.st_mtime_ns <= previous_mtime_ns:
        return None
    return stat.st_size


def _wait_for_file(
    target: Path,
    *,
    timeout_seconds: float,
    previous_mtime_ns: int | None,
    require_stability: bool,
) -> None:
    deadline = time.monotonic() + timeout_seconds
    stable_since: float | None = None
    last_size: int | None = None
    while time.monotonic() <= deadline:
        size = _updated_file_size(target, previous_mtime_ns)
        if size is None:
            time.sleep(_STABILITY_POLL_INTERVAL_SECONDS)
            continue
        if not require_stability:
            return
        now = time.monotonic()
        if size != last_size:
            last_size = size
            stable_since = now
            time.sleep(_STABILITY_POLL_INTERVAL_SECONDS)
            continue
        if stable_since is not None and now - stable_since >= _STABILITY_WINDOW_SECONDS:
            return
        time.sleep(_STABILITY_POLL_INTERVAL_SECONDS)
    raise AppError(
        error_code=ErrorCode.TIMEOUT,
        message=f"Timed out waiting for Ableton Live to write {target}",
        hint="Check Ableton Live for an open dialog or increase --timeout-seconds.",
        exit_code=ExitCode.TIMEOUT,
    )


def _file_menu_prefix(menu_item: str, *, delay_seconds: float = 0.2) -> str:
    return (
        'tell application "System Events"\n'
        "    set liveProc to first application process whose bundle identifier "
        f'is "{_LIVE_BUNDLE_ID}"\n'
        "    set frontmost of liveProc to true\n"
        f"    delay {delay_seconds}\n"
        f'    click menu item "{menu_item}" of menu 1 of menu bar item "File" '
        "of menu bar 1 of liveProc\n"
    )


def _save_dialog_script(
    *, menu_item: str, directory: Path, filename: str, pre_confirm: bool
) -> str:
    escaped_dir = _escape_applescript(str(directory))
    escaped_name = _escape_applescript(filename)
    confirm_step = "    delay 0.5\n    key code 36\n" if pre_confirm else ""
    return (
        _file_menu_prefix(menu_item)
        + confirm_step
        + "    delay 0.6\n"
        + '    keystroke "g" using {command down, shift down}\n'
        + "    delay 0.4\n"
        + f'    keystroke "{escaped_dir}"\n'
        + "    delay 0.2\n"
        + "    key code 36\n"
        + "    delay 0.4\n"
        + '    keystroke "a" using {command down}\n'
        + f'    keystroke "{escaped_name}"\n'
        + "    delay 0.2\n"
        + "    key code 36\n"
        + "end tell"
    )


def save_live_set_ui(
    path: Path | None = None,
    *,
    timeout_seconds: float = _DEFAULT_SAVE_TIMEOUT_SECONDS,
    runner: SubprocessRunner = subprocess.run,
) -> dict[str, Any]:
    if path is None:
        script = _file_menu_prefix("Save Live Set", delay_seconds=0.15) + "end tell"
        _run_applescript(script, action="save the current Live Set", runner=runner)
        return {"saved": True, "path": None, "via_ui": True, "mode": "save"}

    resolved = path.expanduser().resolve()
    if not resolved.parent.exists():
        raise AppError(
            error_code=ErrorCode.INVALID_ARGUMENT,
            message=f"Destination directory does not exist: {resolved.parent}",
            hint="Create the destination directory before running 'song save --path ... --via-ui'.",
            exit_code=ExitCode.INVALID_ARGUMENT,
        )
    previous_mtime_ns = resolved.stat().st_mtime_ns if resolved.exists() else None
    script = _save_dialog_script(
        menu_item="Save Live Set As...",
        directory=resolved.parent,
        filename=resolved.name,
        pre_confirm=False,
    )
    _run_applescript(script, action="save Live Set as a new file", runner=runner)
    _wait_for_file(
        resolved,
        timeout_seconds=timeout_seconds,
        previous_mtime_ns=previous_mtime_ns,
        require_stability=False,
    )
    return {"saved": True, "path": str(resolved), "via_ui": True, "mode": "save_as"}


def collect_and_save_ui(
    *,
    runner: SubprocessRunner = subprocess.run,
) -> dict[str, Any]:
    script = (
        _file_menu_prefix("Collect All and Save")
        + "    delay 0.5\n"
        + "    key code 36\n"
        + "end tell"
    )
    _run_applescript(script, action="collect all and save", runner=runner)
    return {"saved": True, "collected": True, "via_ui": True, "mode": "collect_and_save"}


def export_audio_ui(
    path: Path,
    *,
    timeout_seconds: float = _DEFAULT_EXPORT_TIMEOUT_SECONDS,
    runner: SubprocessRunner = subprocess.run,
) -> dict[str, Any]:
    resolved = path.expanduser().resolve()
    if not resolved.parent.exists():
        raise AppError(
            error_code=ErrorCode.INVALID_ARGUMENT,
            message=f"Destination directory does not exist: {resolved.parent}",
            hint="Create the destination directory before exporting audio.",
            exit_code=ExitCode.INVALID_ARGUMENT,
        )
    previous_mtime_ns = resolved.stat().st_mtime_ns if resolved.exists() else None
    script = _save_dialog_script(
        menu_item="Export Audio/Video...",
        directory=resolved.parent,
        filename=resolved.name,
        pre_confirm=True,
    )
    _run_applescript(script, action="export audio via Live UI", runner=runner)
    _wait_for_file(
        resolved,
        timeout_seconds=timeout_seconds,
        previous_mtime_ns=previous_mtime_ns,
        require_stability=True,
    )
    return {"exported": True, "path": str(resolved), "via_ui": True, "mode": "export_audio"}


def _detect_macos_ableton_app() -> Path | None:
    applications = Path("/Applications")
    if not applications.exists():
        return None
    matches = sorted(applications.glob("Ableton Live*.app"), reverse=True)
    return matches[0] if matches else None


def open_live_set(
    path: Path,
    *,
    app_name: str | None = None,
    runner: SubprocessRunner = subprocess.run,
) -> dict[str, Any]:
    resolved = path.expanduser().resolve()
    if not resolved.exists() or not resolved.is_file():
        raise AppError(
            error_code=ErrorCode.INVALID_ARGUMENT,
            message=f"Live Set file does not exist: {resolved}",
            hint="Pass the path to an existing .als Live Set file.",
            exit_code=ExitCode.INVALID_ARGUMENT,
        )
    if resolved.suffix.lower() != ".als":
        raise AppError(
            error_code=ErrorCode.INVALID_ARGUMENT,
            message=f"Expected an .als file, got: {resolved.name}",
            hint="Pass an Ableton Live Set (.als) path.",
            exit_code=ExitCode.INVALID_ARGUMENT,
        )
    _require_macos("open a Live Set")
    target_app = app_name
    if target_app is None:
        detected = _detect_macos_ableton_app()
        target_app = str(detected) if detected is not None else None
    cmd = ["open", "-a", target_app, str(resolved)] if target_app else ["open", str(resolved)]
    proc = runner(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise AppError(
            error_code=ErrorCode.INTERNAL_ERROR,
            message=f"Failed to open Live Set: {resolved}",
            hint=(proc.stderr or proc.stdout).strip() or "Verify Ableton Live is installed.",
            exit_code=ExitCode.EXECUTION_FAILED,
        )
    return {"opened": True, "path": str(resolved), "app": target_app}
