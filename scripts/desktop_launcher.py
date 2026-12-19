#!/usr/bin/env python3
"""Development launcher for the Tauri shell and the local Python engine.

This is NOT packaging: it starts the engine from the current Python environment
and starts the Tauri shell with `cargo run`. It exists so a developer does not
need two terminals or paste a launch URL (which carries a bearer token) by hand.

The launcher never prints the Local URL or token. It validates that the URL the
engine prints is loopback http, hands it to the shell only through its child
environment, and stops the engine when the shell exits or startup fails.
"""

from __future__ import annotations

import argparse
import math
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

ENGINE_URL_ENV = "COPILOT_RAG_BENCHMARK_ENGINE_URL"
LOCAL_URL_PREFIX = "Local URL:"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SHELL_COMMAND = (
    "cargo",
    "run",
    "--manifest-path",
    str(REPO_ROOT / "apps" / "desktop" / "src-tauri" / "Cargo.toml"),
)


class DesktopLaunchError(RuntimeError):
    """A safe, user-facing launch failure that never embeds a token or URL."""


@dataclass(frozen=True)
class LaunchResult:
    shell_returncode: int
    engine_stopped: bool


def parse_local_url_line(line: str) -> str | None:
    """Return a validated loopback http URL only from an engine `Local URL:` line."""

    stripped = line.strip()
    if not stripped.startswith(LOCAL_URL_PREFIX):
        return None
    raw = stripped[len(LOCAL_URL_PREFIX) :].strip()
    if not raw:
        raise DesktopLaunchError("The engine printed an empty Local URL.")
    if "\\" in raw or any(ord(character) < 0x20 or ord(character) == 0x7F for character in raw):
        raise DesktopLaunchError(
            "The engine printed a Local URL with parser-confusable backslashes or control characters; refusing to open it."
        )
    try:
        parsed = urlsplit(raw)
        _ = parsed.port
    except ValueError as exc:
        raise DesktopLaunchError("The engine printed an invalid Local URL.") from exc
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "http" or host not in LOOPBACK_HOSTS:
        raise DesktopLaunchError("The engine printed a Local URL that is not loopback http; refusing to open it.")
    if parsed.username is not None or parsed.password is not None:
        raise DesktopLaunchError("The engine printed a Local URL with embedded credentials; refusing to open it.")
    return raw


def engine_command(workspace: Path | None) -> list[str]:
    """Build the local engine command for the current Python environment."""

    command = [sys.executable, "-u", "-m", "copilot_rag_benchmark"]
    if workspace is not None:
        command.extend(["-w", str(workspace)])
    command.extend(["serve", "--no-open"])
    return command


def _process_group_alive(process: subprocess.Popen[str]) -> bool:
    if os.name == "posix":
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            return False
        except OSError:
            return process.poll() is None
        return True
    return process.poll() is None


def _stop_engine(process: subprocess.Popen[str]) -> bool:
    """Stop the process and its POSIX session group (shell descendants included)."""

    if os.name == "posix":
        if not _process_group_alive(process):
            return True
        for sig, deadline_seconds in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
            try:
                os.killpg(process.pid, sig)
            except ProcessLookupError:
                process.poll()
                return True
            deadline = time.monotonic() + deadline_seconds
            while time.monotonic() < deadline:
                process.poll()
                if not _process_group_alive(process):
                    return True
                time.sleep(0.05)
        process.poll()
        return not _process_group_alive(process)
    if process.poll() is not None:
        return True
    try:
        process.terminate()
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            return False
    except OSError:
        if process.poll() is None:
            return False
    return process.poll() is not None


def _drain_url_reader(stream: object, messages: queue.Queue[tuple[str, str | None]]) -> None:
    """Read stdout until a URL line; then keep draining silently to avoid a pipe block."""

    found = False
    try:
        for line in stream:  # type: ignore[union-attr]
            if found:
                continue
            try:
                url = parse_local_url_line(str(line))
            except DesktopLaunchError as exc:
                found = True
                messages.put(("error", str(exc)))
                continue
            if url is not None:
                found = True
                messages.put(("url", url))
    except (OSError, ValueError):
        if not found:
            messages.put(("error", "The engine output stream could not be read."))
    finally:
        messages.put(("eof", None))


def launch_desktop(
    *,
    engine: Sequence[str],
    shell: Sequence[str],
    startup_timeout: float = 30.0,
) -> LaunchResult:
    """Start engine, hand its loopback URL to shell only via env, and clean up."""

    if not math.isfinite(startup_timeout) or startup_timeout <= 0:
        raise DesktopLaunchError("startup_timeout must be a finite positive number.")
    if not engine or not shell:
        raise DesktopLaunchError("engine and shell commands must be non-empty.")
    print("Starting the local engine…", flush=True)
    try:
        engine_process = subprocess.Popen(
            list(engine),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            start_new_session=os.name == "posix",
        )
    except OSError as exc:
        raise DesktopLaunchError(f"Could not start the local engine: {type(exc).__name__}.") from exc
    assert engine_process.stdout is not None
    messages: queue.Queue[tuple[str, str | None]] = queue.Queue()
    reader = threading.Thread(
        target=_drain_url_reader,
        args=(engine_process.stdout, messages),
        name="desktop-launcher-engine-output",
        daemon=True,
    )
    reader.start()
    deadline = time.monotonic() + startup_timeout
    url: str | None = None
    try:
        while url is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise DesktopLaunchError(f"The engine did not print a Local URL within {startup_timeout:g} seconds.")
            try:
                kind, value = messages.get(timeout=remaining)
            except queue.Empty as exc:
                raise DesktopLaunchError(
                    f"The engine did not print a Local URL within {startup_timeout:g} seconds."
                ) from exc
            if kind == "url":
                url = value
            elif kind == "error":
                raise DesktopLaunchError(value or "The engine output stream could not be read.")
            elif kind == "eof":
                try:
                    code = engine_process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    code = engine_process.poll()
                raise DesktopLaunchError(
                    "The engine exited before printing a Local URL"
                    + (f" (exit code {code})." if code is not None else ".")
                )
    except BaseException:
        _stop_engine(engine_process)
        raise

    child_env = os.environ.copy()
    child_env[ENGINE_URL_ENV] = url
    try:
        print("Local engine ready; starting desktop shell…", flush=True)
        shell_process = subprocess.Popen(
            list(shell), env=child_env, start_new_session=os.name == "posix"
        )
    except BaseException as exc:
        _stop_engine(engine_process)
        if isinstance(exc, OSError):
            raise DesktopLaunchError(f"Could not start the desktop shell: {type(exc).__name__}.") from exc
        raise
    try:
        print("Desktop shell started. Closing it stops the local engine.", flush=True)
        try:
            returncode = shell_process.wait()
        except KeyboardInterrupt:
            _stop_engine(shell_process)
            returncode = 130
    except BaseException:
        _stop_engine(shell_process)
        raise
    finally:
        _stop_engine(shell_process)
        stopped = _stop_engine(engine_process)
    return LaunchResult(shell_returncode=returncode, engine_stopped=stopped)


def _positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("timeout must be a number") from exc
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("timeout must be a finite positive number")
    return parsed


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=None, help="Optional workspace passed to `serve` as -w.")
    parser.add_argument("--timeout", type=_positive_float, default=30.0, help="Engine URL startup timeout seconds.")
    parser.add_argument(
        "--shell-command",
        nargs=argparse.REMAINDER,
        default=None,
        help="Command for the desktop shell (default: cargo run --manifest-path …).",
    )
    args = parser.parse_args(argv)
    shell = tuple(args.shell_command) if args.shell_command else DEFAULT_SHELL_COMMAND
    if shell and shell[0] == "--":
        shell = shell[1:]
    try:
        result = launch_desktop(
            engine=engine_command(args.workspace),
            shell=shell,
            startup_timeout=args.timeout,
        )
    except DesktopLaunchError as exc:
        print(f"Desktop launch failed: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return result.shell_returncode


if __name__ == "__main__":
    raise SystemExit(main())
