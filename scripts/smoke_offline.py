"""Offline smoke launcher for the Claude Code acceptance path.

The smoke guide (``docs/claude-code-smoke.md``) points every step at the real
provider routes, which need a live ``ANTHROPIC_API_KEY``. The config validator
only accepts real adapter types (``anthropic``, ``openai_compatible``) by
design: the provider boundary must never let an opaque YAML value wire up an
arbitrary adapter. A fixture-backed fake adapter is therefore injectable only
through Python (``create_app(adapters=...)``), not through pure YAML.

This launcher wires the checked-in ``FakeProviderAdapter`` under the example
config's provider names so the smoke guide's curl commands run verbatim with no
network and no API key:

    uv run python scripts/smoke_offline.py

It then serves the same ``/v1/messages`` ingress the live gateway serves.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from llm_gateway_advisor.adapters.base import ProviderAdapter
from llm_gateway_advisor.adapters.fake import FakeProviderAdapter
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import Settings, load_settings

REPO_ROOT = Path(__file__).resolve().parents[1]
MESSAGES_FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "messages"
STREAMING_FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "streaming"

# The example config route ``glm51-with-gpt55-advisor`` resolves to
# executor provider1 and advisor provider3. Offline adapters are injected under
# those same names so route resolution is unchanged from the live path.
EXECUTOR_PROVIDER = "provider1"
ADVISOR_PROVIDER = "provider3"


class _OfflineExecutorAdapter(FakeProviderAdapter):
    """Executor fake backed by an in-memory merged fixture.

    The smoke guide sends two requests to the same executor alias: a
    non-streaming POST (``complete()``) and a streaming POST (``stream()``).
    The checked-in fixtures split those shapes across two files -
    ``messages/success.basic.json`` carries ``provider_behavior.response`` and
    ``streaming/stream-tool-use-advisor-hold.json`` carries
    ``provider_behavior.stream_events`` - so the launcher merges them instead
    of authoring a new fixture file.
    """

    def __init__(self, fixture: Mapping[str, Any], provider_name: str) -> None:
        super().__init__(fixture_dir=REPO_ROOT, fixture_id="offline-merged-executor", provider_name=provider_name)
        self._merged_fixture = fixture

    def _load_fixture(self) -> Mapping[str, Any]:
        return self._merged_fixture


def _load_fixture(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _build_merged_executor_fixture() -> dict[str, Any]:
    non_stream = _load_fixture(MESSAGES_FIXTURE_DIR / "success.basic.json")
    streaming = _load_fixture(STREAMING_FIXTURE_DIR / "stream-tool-use-advisor-hold.json")
    return {
        "fixture_id": "offline-merged-executor",
        "provider_behavior": {
            "adapter": "fake",
            "response": non_stream["provider_behavior"]["response"],
            "stream_events": streaming["provider_behavior"]["stream_events"],
        },
    }


def create_offline_app(settings: Settings | None = None) -> Any:
    """Build a gateway app backed by fixture-replaying fake adapters.

    The executor (provider1) answers both the non-streaming ``complete()`` and
    streaming ``stream()`` smoke requests from a merged fixture; the advisor
    (provider3) answers advisor ``complete()`` consultations with the
    non-streaming text fixture. No network calls are made.
    """

    app_settings = settings or load_settings()
    executor = _OfflineExecutorAdapter(
        fixture=_build_merged_executor_fixture(),
        provider_name=EXECUTOR_PROVIDER,
    )
    advisor = FakeProviderAdapter(
        fixture_dir=MESSAGES_FIXTURE_DIR,
        fixture_id="non_stream_text_minimal",
        provider_name=ADVISOR_PROVIDER,
    )
    adapters: dict[str, ProviderAdapter] = {
        EXECUTOR_PROVIDER: executor,
        ADVISOR_PROVIDER: advisor,
    }
    return create_app(settings=app_settings, adapters=adapters)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the smoke guide offline with fixture-replaying adapters.",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(list(argv) if argv is not None else None)

    import uvicorn

    uvicorn.run(create_offline_app(), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
