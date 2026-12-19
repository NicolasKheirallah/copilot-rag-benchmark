"""Child-process entry point for opt-in provider plugin isolation (line-delimited JSON)."""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path


def main() -> int:
    for stream in (sys.stdin, sys.stdout):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")
    protocol = sys.stdout
    protocol.write(json.dumps({"ready": True}) + "\n")
    protocol.flush()
    with contextlib.redirect_stdout(sys.stderr):
        from ..errors import ConfigError, ProviderError
        from ..models import DatasetBundle, ProviderConfig, Query, RetrievalResponse
        from ..workspace import Workspace
        from . import registry
        from .http import UrllibTransport

        provider = None
        try:
            init = json.loads(sys.stdin.readline())
            registry.load_provider_plugins()
            config = ProviderConfig.model_validate(init["config"])
            bundle = DatasetBundle.model_validate(init["bundle"])
            workspace = Workspace(Path(init["workspace_root"]))
            key = config.provider
            factory = registry._PLUGIN_FACTORIES.get(key)
            if factory is None:
                raise ConfigError(f"Plugin provider '{key}' is not registered in the worker.")
            provider = factory(
                config=config, bundle=bundle, workspace=workspace, transport=UrllibTransport()
            )
            protocol.write(json.dumps({"ok": True}) + "\n")
        except Exception as exc:  # report typed startup failure to parent
            protocol.write(json.dumps({"ok": False, "code": getattr(exc, "code", "PLUGIN_WORKER_FAILED"),
                                       "message": str(exc)[:500], "type": type(exc).__name__}) + "\n")
            protocol.flush()
            return 1
        protocol.flush()
        for line in sys.stdin:
            if not line.strip():
                continue
            try:
                request = json.loads(line)
                if request.get("action") == "close":
                    break
                query = Query.model_validate(request["query"])
                response = provider.query(
                    query, limit=int(request["limit"]), timeout_seconds=float(request["timeout_seconds"])
                )
                if not isinstance(response, RetrievalResponse):
                    raise ProviderError("Plugin provider did not return RetrievalResponse.", code="PLUGIN_WORKER_INVALID_RESPONSE")
                protocol.write(json.dumps({"ok": True, "response": response.model_dump(mode="json")}) + "\n")
            except Exception as exc:
                protocol.write(json.dumps({"ok": False, "code": getattr(exc, "code", "PLUGIN_WORKER_FAILED"),
                                           "message": str(exc)[:500], "type": type(exc).__name__}) + "\n")
            protocol.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
