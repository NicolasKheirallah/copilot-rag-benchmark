"""Parent-side proxy that runs a registered plugin's factory/provider in a child Python process."""

from __future__ import annotations

import collections
import contextlib
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from typing import Any

from ..errors import ConfigError, ProviderError
from ..models import DatasetBundle, ProviderCapabilities, ProviderConfig, Query, RetrievalResponse
from ..workspace import Workspace
from .base import Provider
from .plugin_policy import plugin_os_sandbox_enabled


class SubprocessPluginProvider(Provider):
    """Line-delimited JSON RPC proxy; child isolation is process-level, not an OS sandbox."""

    def __init__(
        self,
        *,
        key: str,
        config: ProviderConfig,
        capabilities: ProviderCapabilities,
        bundle: DatasetBundle,
        workspace: Workspace,
    ) -> None:
        super().__init__(config, capabilities)
        self._lines: queue.Queue[str | None] = queue.Queue()
        self._stderr: collections.deque[str] = collections.deque(maxlen=40)
        self._request_lock = threading.RLock()
        env = os.environ.copy()
        env["COPILOT_RAG_PLUGIN_ISOLATION"] = "0"
        command = [sys.executable, "-m", "copilot_rag_benchmark.providers.plugin_worker"]
        if plugin_os_sandbox_enabled():
            if sys.platform != "darwin" or shutil.which("sandbox-exec") is None:
                raise ConfigError("OS plugin sandbox is currently implemented only with macOS sandbox-exec.")
            profile = (
                "(version 1)(deny default)(allow process*)(allow sysctl-read)"
                "(allow mach-lookup)(allow file-read*)"
                '(allow file-write-data (literal "/dev/null"))'
            )
            command = ["sandbox-exec", "-p", profile, *command]
            env["COPILOT_RAG_PLUGIN_OS_SANDBOX"] = "0"
        self._process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", bufsize=1, env=env,
        )
        assert self._process.stdin is not None and self._process.stdout is not None and self._process.stderr is not None
        threading.Thread(
            target=self._pump_stdout, args=(self._process.stdout, self._lines), daemon=True
        ).start()
        threading.Thread(
            target=self._pump_stderr, args=(self._process.stderr, self._stderr), daemon=True
        ).start()
        try:
            self._read_json(timeout=15.0)  # worker ready marker
            self._request(
                {"config": config.model_dump(mode="json"), "bundle": bundle.model_dump(mode="json"),
                 "workspace_root": str(workspace.root)},
                timeout=15.0,
            )
        except Exception:
            self.close()
            raise

    @staticmethod
    def _pump_stdout(stdout: Any, lines: queue.Queue[str | None]) -> None:
        for line in stdout:
            lines.put(line)
        lines.put(None)

    @staticmethod
    def _pump_stderr(stderr: Any, collected: collections.deque[str]) -> None:
        for line in stderr:
            collected.append(line.rstrip()[:500])

    @staticmethod
    def _close_process_streams(process: Any) -> None:
        for name in ("stdin", "stdout", "stderr"):
            stream = getattr(process, name, None)
            if stream is not None:
                with contextlib.suppress(Exception):
                    stream.close()

    def _terminate_after_timeout(self) -> None:
        process = getattr(self, "_process", None)
        if process is None:
            return
        if process.poll() is None:
            with contextlib.suppress(OSError):
                process.kill()
            with contextlib.suppress(subprocess.TimeoutExpired, OSError):
                process.wait(timeout=2.0)
        self._close_process_streams(process)

    def _read_json(self, *, timeout: float) -> dict[str, Any]:
        try:
            line = self._lines.get(timeout=timeout)
        except queue.Empty as exc:
            self._terminate_after_timeout()
            raise ProviderError(
                f"Plugin worker timed out after {timeout:.1f}s; worker terminated.",
                code="PLUGIN_WORKER_TIMEOUT",
            ) from exc
        if line is None:
            detail = "; ".join(self._stderr)[-800:]
            raise ProviderError(
                f"Plugin worker exited unexpectedly{(': ' + detail) if detail else ''}.",
                code="PLUGIN_WORKER_EXITED",
            )
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ProviderError("Plugin worker returned malformed JSON.", code="PLUGIN_WORKER_PROTOCOL") from exc
        if not isinstance(payload, dict):
            raise ProviderError("Plugin worker returned a non-object message.", code="PLUGIN_WORKER_PROTOCOL")
        if payload.get("ok") is False:
            raise ProviderError(
                str(payload.get("message") or "Plugin worker failed."),
                code=str(payload.get("code") or "PLUGIN_WORKER_FAILED"),
            )
        return payload

    def _get_request_lock(self) -> threading.RLock:
        lock = getattr(self, "_request_lock", None)
        if lock is None:
            lock = threading.RLock()
            self._request_lock = lock
        return lock

    def _request(self, payload: dict[str, Any], *, timeout: float) -> dict[str, Any]:
        with self._get_request_lock():
            if self._process.poll() is not None:
                raise ProviderError("Plugin worker is not running.", code="PLUGIN_WORKER_EXITED")
            assert self._process.stdin is not None
            try:
                self._process.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
                self._process.stdin.flush()
            except (BrokenPipeError, OSError) as exc:
                raise ProviderError("Plugin worker pipe closed.", code="PLUGIN_WORKER_EXITED") from exc
            return self._read_json(timeout=timeout)

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        # The lock serializes local callers ahead of the worker. Its queue wait
        # is scheduling backpressure, not worker execution time, so start the
        # wall-clock allowance only after acquiring it.
        with self._get_request_lock():
            started = time.monotonic()
            wallet_timeout = max(0.1, timeout_seconds) + 2.0
            payload = self._request(
                {"action": "query", "query": query.model_dump(mode="json"),
                 "limit": limit, "timeout_seconds": timeout_seconds},
                timeout=wallet_timeout,
            )
            response = RetrievalResponse.model_validate(payload.get("response"))
            if time.monotonic() - started > timeout_seconds + 2.0:
                raise ProviderError("Plugin worker exceeded wall-clock allowance.", code="PLUGIN_WORKER_TIMEOUT")
            return response

    def close(self) -> None:
        process = getattr(self, "_process", None)
        if process is None:
            return
        if process.poll() is None:
            try:
                if process.stdin is not None:
                    process.stdin.write(json.dumps({"action": "close"}) + "\n")
                    process.stdin.flush()
            except (BrokenPipeError, OSError):
                pass
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    process.kill()
        self._close_process_streams(process)

    def __del__(self) -> None:
        with contextlib.suppress(Exception):
            self.close()
