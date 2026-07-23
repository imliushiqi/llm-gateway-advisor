"""Package-owned offline Claude Code Messages smoke acceptance."""

from __future__ import annotations

import json
import tempfile
from collections.abc import Mapping
from importlib.resources import files
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.base import ProviderAdapter
from llm_gateway_advisor.adapters.fake import FakeProviderAdapter
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import Settings, load_settings

EXECUTOR_PROVIDER = "provider1"
ADVISOR_PROVIDER = "provider3"
_RESOURCE_PACKAGE = "llm_gateway_advisor.resources"


def fixture_text(name: str) -> str:
    """Read a named, minimal Claude smoke fixture from package resources."""

    scope = "advisor" if name == "non-stream-text-minimal.json" else "executor"
    return files(_RESOURCE_PACKAGE).joinpath("fixtures", scope, name).read_text(encoding="utf-8")


def _fixture(name: str) -> dict[str, Any]:
    return json.loads(fixture_text(name))


def _materialize_fixture_scopes() -> tuple[tempfile.TemporaryDirectory[str], Path, Path]:
    """Materialize package files into distinct adapter glob scopes.

    ``FakeProviderAdapter`` deliberately loads a real directory with ``Path.glob``.
    Keeping executor and advisor files in separate directories guarantees its shared
    ``non_stream_text_minimal`` fixture id is never ambiguous.
    """

    temporary = tempfile.TemporaryDirectory(prefix="llm-gateway-advisor-smoke-")
    root = Path(temporary.name)
    executor_dir = root / "executor"
    advisor_dir = root / "advisor"
    executor_dir.mkdir()
    advisor_dir.mkdir()
    for name in ("success.basic.json", "stream-tool-use-advisor-hold.json"):
        (executor_dir / name).write_text(fixture_text(name), encoding="utf-8")
    (advisor_dir / "non-stream-text-minimal.json").write_text(
        fixture_text("non-stream-text-minimal.json"), encoding="utf-8"
    )
    return temporary, executor_dir, advisor_dir


def _build_merged_executor_fixture(executor_dir: Path) -> Mapping[str, Any]:
    non_stream = json.loads((executor_dir / "success.basic.json").read_text(encoding="utf-8"))
    streaming = json.loads(
        (executor_dir / "stream-tool-use-advisor-hold.json").read_text(encoding="utf-8")
    )
    return {
        "fixture_id": "offline_merged_executor",
        "provider_behavior": {
            "adapter": "fake",
            "response": non_stream["provider_behavior"]["response"],
            "stream_events": streaming["provider_behavior"]["stream_events"],
        },
    }


class _OfflineExecutorAdapter(FakeProviderAdapter):
    def __init__(self, fixture: Mapping[str, Any]) -> None:
        super().__init__(Path("."), fixture_id="offline_merged_executor", provider_name=EXECUTOR_PROVIDER)
        self._fixture = fixture

    def _load_fixture(self) -> Mapping[str, Any]:
        return self._fixture


def create_offline_app(settings: Settings | None = None) -> FastAPI:
    """Create the real gateway routes with Python-injected, zero-network fakes."""

    temporary, executor_dir, advisor_dir = _materialize_fixture_scopes()
    adapters: dict[str, ProviderAdapter] = {
        EXECUTOR_PROVIDER: _OfflineExecutorAdapter(_build_merged_executor_fixture(executor_dir)),
        ADVISOR_PROVIDER: FakeProviderAdapter(
            fixture_dir=advisor_dir,
            fixture_id="non_stream_text_minimal",
            provider_name=ADVISOR_PROVIDER,
        ),
    }
    app = create_app(settings=settings or load_settings(), adapters=adapters)
    # Retain the scoped materialization as long as the FastAPI app can serve requests.
    app.state.offline_fixture_tempdir = temporary
    return app


def _parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    frames: list[tuple[str, dict[str, Any]]] = []
    for frame in body.strip().split("\n\n"):
        event_name: str | None = None
        data_lines: list[str] = []
        for line in frame.splitlines():
            if line.startswith("event: "):
                event_name = line.removeprefix("event: ")
            elif line.startswith("data: "):
                data_lines.append(line.removeprefix("data: "))
        if event_name is not None:
            frames.append((event_name, json.loads("\n".join(data_lines))))
    return frames


def run_offline_smoke(
    agent: Literal["claude-code", "all"] = "all", *, settings: Settings | None = None
) -> int:
    """Exercise the real Messages ingress once, without binding a socket."""

    if agent not in {"claude-code", "all"}:
        print("smoke failed: unsupported agent")
        return 1
    app = create_offline_app(settings=settings)
    try:
        with TestClient(app) as client:
            non_stream = client.post("/v1/messages", json=_fixture("success.basic.json")["input"]["body"])
            payload = non_stream.json()
            assert non_stream.status_code == 200
            assert payload["model"] == "glm51-with-gpt55-advisor"
            assert any(block["type"] == "text" for block in payload["content"])
            assert payload["usage"]["input_tokens"] >= 0
            assert payload["usage"]["output_tokens"] >= 0
            print("claude-code non-stream: passed")

            with client.stream(
                "POST", "/v1/messages", json=_fixture("stream-tool-use-advisor-hold.json")["input"]["body"]
            ) as stream:
                assert stream.status_code == 200
                events = _parse_sse(stream.read().decode())
            names = [name for name, _ in events]
            block_types = [data.get("block_type") for name, data in events if name == "content_block_start"]
            assert names[0] == "message_start" and names[-1] == "message_stop"
            assert block_types.index("tool_use") < block_types.index("tool_result")
            assert {"advisor_hold", "advisor_result_injected", "executor_resume"}.isdisjoint(names)
            print("claude-code advisor-resume: passed")

            rejected = client.post(
                "/v1/messages",
                json={**_fixture("success.basic.json")["input"]["body"], "provider": "not-allowed"},
            )
            assert rejected.status_code == 400
            assert rejected.json()["error"]["type"] == "invalid_request_error"
            print("claude-code safe-rejection: passed")

        assert all(adapter.network_calls == 0 for adapter in app.state.adapters.values())
        print("claude-code network-free: passed")
        return 0
    except (AssertionError, KeyError, TypeError, ValueError):
        print("smoke failed")
        return 1
    finally:
        app.state.offline_fixture_tempdir.cleanup()
