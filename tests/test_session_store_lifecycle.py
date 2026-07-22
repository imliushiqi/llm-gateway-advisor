from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.fake import FakeProviderAdapter
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import ProviderEndpoint, RouteConfig, Settings
from llm_gateway_advisor.ledger.memory import MemorySessionStore
from llm_gateway_advisor.ledger.sqlite import SQLiteSessionStore


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "messages"


def _settings(database_path: Path, *, backend: str = "sqlite") -> Settings:
    return Settings(
        routes={
            "ledger-alias": RouteConfig(
                executor=ProviderEndpoint(provider="fake", model="fake-executor-model"),
                advisor=ProviderEndpoint(provider="fake", model="fake-advisor-model"),
            )
        },
        providers={"fake": {"enabled": True, "adapter": "fake"}},
        ledger={"backend": backend, "database_path": database_path},
    )


def _adapter() -> FakeProviderAdapter:
    return FakeProviderAdapter(fixture_dir=FIXTURE_DIR, fixture_id="non_stream_text_minimal")


def _body() -> dict[str, object]:
    return {
        "model": "ledger-alias",
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 64,
        "metadata": {"thread_id": "durable-thread"},
    }


def test_configured_sqlite_store_lifecycle_and_reopen_recover_session_usage(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    settings = _settings(database_path)
    first_app = create_app(settings=settings, adapters={"fake": _adapter()})

    assert isinstance(first_app.state.ledger, SQLiteSessionStore)
    assert first_app.state.ledger._connection is None
    with TestClient(first_app) as client:
        assert first_app.state.ledger._connection is not None
        response = client.post("/v1/messages", json=_body())
        assert response.status_code == 200
        first_context = client.app.state.ledger
    assert first_app.state.ledger._connection is None

    second_app = create_app(settings=settings, adapters={"fake": _adapter()})
    with TestClient(second_app) as client:
        recovered = client.app.state.ledger
        context = __import__("asyncio").run(recovered.context_for_request({"thread_id": "durable-thread"}))
        assert context.gateway_session_id is not None
        usage = __import__("asyncio").run(recovered.session_usage_summary(context.gateway_session_id))
        assert usage is not None
        assert usage.usage_summary == {"input_tokens": 12, "output_tokens": 16, "total_tokens": 0}
    assert second_app.state.ledger._connection is None
    assert first_context is first_app.state.ledger


def test_injected_memory_store_supports_endpoint_without_database(tmp_path: Path) -> None:
    store = MemorySessionStore()
    app = create_app(
        settings=_settings(tmp_path / "unused.db", backend="memory"),
        adapters={"fake": _adapter()},
        ledger=store,
    )

    with TestClient(app) as client:
        response = client.post(
            "/v1/messages",
            json=_body(),
            headers={"x-gateway-session-id": "attacker-controlled"},
        )
        assert response.status_code == 200
        assert len(store.entries) == 1
        assert "thread_id=durable-thread" in store.entries
