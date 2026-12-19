"""Development launcher safety: loopback-only URLs, env-only token handoff and cleanup."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import pytest


def _load_launcher():
    path = Path(__file__).resolve().parents[1] / "scripts" / "desktop_launcher.py"
    spec = importlib.util.spec_from_file_location("desktop_launcher_for_tests", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_script(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


def test_parse_local_url_line_accepts_only_uncredentialed_loopback_http() -> None:
    launcher = _load_launcher()
    for url in (
        "http://127.0.0.1:8792/?token=test",
        "http://localhost:8792/",
        "http://[::1]:8792/?token=test",
    ):
        assert launcher.parse_local_url_line(f"  Local URL: {url}\n") == url
    assert launcher.parse_local_url_line("Copilot RAG Benchmark local server\n") is None
    for bad in (
        "https://127.0.0.1:8792/?token=private-token",
        "http://example.com/?token=private-token",
        "http://127.0.0.1.example.com/?token=private-token",
        "http://user:password@127.0.0.1:8792/?token=private-token",
        "not a url private-token",
        "http://127.0.0.1:not-a-port/?token=private-token",
        r"http://evil.com\@127.0.0.1:8792/?token=private-token",
        "http://127.0.0.1:8792/?token=private-token\x00",
    ):
        with pytest.raises(launcher.DesktopLaunchError) as captured:
            launcher.parse_local_url_line(f"Local URL: {bad}")
        assert "private-token" not in str(captured.value)
    for bad_timeout in ("nan", "inf", "-inf", "0", "-1"):
        with pytest.raises(argparse.ArgumentTypeError, match="finite positive number|positive"):
            launcher._positive_float(bad_timeout)
    with pytest.raises(launcher.DesktopLaunchError, match="finite positive"):
        launcher.launch_desktop(
            engine=[sys.executable, "-c", "pass"],
            shell=[sys.executable, "-c", "pass"],
            startup_timeout=float("nan"),
        )


def test_launch_hands_token_only_to_child_environment_and_stops_engine(tmp_path: Path, capsys) -> None:
    launcher = _load_launcher()
    engine = _write_script(
        tmp_path / "fake_engine.py",
        "import time\n"
        "print('Copilot RAG Benchmark local server', flush=True)\n"
        "print('  Local URL: http://127.0.0.1:6543/?token=launcher-secret', flush=True)\n"
        "time.sleep(60)\n",
    )
    handoff = tmp_path / "handoff.json"
    shell = _write_script(
        tmp_path / "fake_shell.py",
        "import json, os, sys\n"
        "from pathlib import Path\n"
        "Path(sys.argv[1]).write_text(json.dumps({'url': os.environ.get('COPILOT_RAG_BENCHMARK_ENGINE_URL'), "
        "'argv': sys.argv[2:]}), encoding='utf-8')\n",
    )
    result = launcher.launch_desktop(
        engine=[sys.executable, str(engine)],
        shell=[sys.executable, str(shell), str(handoff), "desktop-arg"],
        startup_timeout=10,
    )
    assert result.shell_returncode == 0 and result.engine_stopped is True
    observed = json.loads(handoff.read_text(encoding="utf-8"))
    assert observed == {"url": "http://127.0.0.1:6543/?token=launcher-secret", "argv": ["desktop-arg"]}
    captured = capsys.readouterr()
    assert "launcher-secret" not in captured.out + captured.err
    assert "Local URL" not in captured.out + captured.err


def test_invalid_url_blocks_shell_and_engine_exit_has_a_safe_error(tmp_path: Path) -> None:
    launcher = _load_launcher()
    marker = tmp_path / "shell-ran"
    shell = _write_script(
        tmp_path / "marker_shell.py",
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n",
    )
    invalid_engine = _write_script(
        tmp_path / "invalid_engine.py",
        "import time\n"
        "print('  Local URL: http://example.com/?token=do-not-leak', flush=True)\n"
        "time.sleep(60)\n",
    )
    with pytest.raises(launcher.DesktopLaunchError, match="not loopback http") as captured:
        launcher.launch_desktop(
            engine=[sys.executable, str(invalid_engine)],
            shell=[sys.executable, str(shell)],
            startup_timeout=5,
        )
    assert "do-not-leak" not in str(captured.value)
    assert not marker.exists()

    early_exit = _write_script(tmp_path / "early_exit.py", "print('starting', flush=True)\nraise SystemExit(7)\n")
    with pytest.raises(launcher.DesktopLaunchError, match="exited before printing a Local URL"):
        launcher.launch_desktop(
            engine=[sys.executable, str(early_exit)],
            shell=[sys.executable, str(shell)],
            startup_timeout=5,
        )
    assert not marker.exists()


def test_startup_timeout_is_enforced(tmp_path: Path) -> None:
    launcher = _load_launcher()
    silent_engine = _write_script(tmp_path / "silent_engine.py", "import time\ntime.sleep(60)\n")
    started = time.monotonic()
    with pytest.raises(launcher.DesktopLaunchError, match="did not print a Local URL"):
        launcher.launch_desktop(
            engine=[sys.executable, str(silent_engine)],
            shell=[sys.executable, "-c", "pass"],
            startup_timeout=0.4,
        )
    assert time.monotonic() - started < 10


def test_engine_command_passes_workspace_as_global_option_before_serve(tmp_path: Path) -> None:
    launcher = _load_launcher()
    command = launcher.engine_command(tmp_path)
    assert command[:4] == [sys.executable, "-u", "-m", "copilot_rag_benchmark"]
    assert command[4:7] == ["-w", str(tmp_path), "serve"]
    assert "--no-open" in command
    assert not any("token" in part.lower() for part in command)
    with pytest.raises(launcher.DesktopLaunchError, match="must be non-empty"):
        launcher.launch_desktop(engine=[], shell=[sys.executable, "-c", "pass"])
    with pytest.raises(launcher.DesktopLaunchError, match="must be non-empty"):
        launcher.launch_desktop(engine=[sys.executable, "-c", "pass"], shell=[])
    assert "apps/desktop/src-tauri/Cargo.toml" in " ".join(launcher.DEFAULT_SHELL_COMMAND).replace("\\", "/")


def test_launcher_stops_shell_descendants_after_the_shell_exits(tmp_path: Path) -> None:
    if os.name != "posix":
        pytest.skip("POSIX process-group descendant cleanup")
    launcher = _load_launcher()
    engine = _write_script(
        tmp_path / "fake_engine.py",
        "import time\n"
        "print('  Local URL: http://127.0.0.1:6543/?token=launcher-secret', flush=True)\n"
        "time.sleep(60)\n",
    )
    child_pid = tmp_path / "child.pid"
    shell = _write_script(
        tmp_path / "fake_shell_with_child.py",
        "import subprocess, sys, time\n"
        "from pathlib import Path\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        "Path(sys.argv[1]).write_text(str(child.pid), encoding='utf-8')\n"
        "time.sleep(0.2)\n",
    )
    result = launcher.launch_desktop(
        engine=[sys.executable, str(engine)],
        shell=[sys.executable, str(shell), str(child_pid)],
        startup_timeout=10,
    )
    assert result.shell_returncode == 0 and result.engine_stopped is True
    pid = int(child_pid.read_text(encoding="utf-8"))
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.05)
    else:
        pytest.fail(f"shell descendant {pid} survived launcher cleanup")
