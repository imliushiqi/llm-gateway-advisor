from __future__ import annotations

import inspect

import pytest

from llm_gateway_advisor.ledger.base import SessionStore
from llm_gateway_advisor.ledger.memory import MemorySessionStore


@pytest.mark.asyncio
async def test_memory_store_implements_async_session_store_contract() -> None:
    store: SessionStore = MemorySessionStore()

    for method_name in (
        "open",
        "close",
        "context_for_request",
        "context_for",
        "append_finalized",
        "list_sessions",
        "session_usage_summary",
        "reserve_budget",
        "settle_budget",
    ):
        assert callable(getattr(store, method_name))

    opening = store.open()
    assert inspect.isawaitable(opening)
    await opening
    await store.close()
    await store.close()


@pytest.mark.asyncio
async def test_memory_store_uses_only_scalar_body_identity_and_ignores_headers() -> None:
    store = MemorySessionStore()
    await store.open()

    first = await store.context_for_request({"user_id": "user-123", "thread_id": "thread-456"})
    second = await store.context_for_request({"thread_id": "thread-456", "user_id": "user-123"})
    nested = await store.context_for_request({"thread_id": {"value": "thread-456"}})
    forged = await store.context_for_request(
        None,
        inbound_headers={"x-gateway-session-id": "external-session"},
    )

    assert first.gateway_session_id is not None
    assert first.gateway_session_id.startswith("gw_")
    assert first.gateway_session_id == second.gateway_session_id
    assert nested.stateless_path is True
    assert forged.stateless_path is True
    assert forged.gateway_session_id is None


@pytest.mark.asyncio
async def test_memory_store_finalized_records_are_safe_read_models() -> None:
    store = MemorySessionStore()
    context = await store.context_for_request({"thread_id": "thread-456"})

    await store.append_finalized(
        context.gateway_session_id,
        transcript={
            "message_count": 2,
            "content": "secret body",
            "messages": [{"content": "raw prompt"}],
        },
        usage_summary={"total_tokens": 7, "api_key": "sk-test-secret"},
        provider_metadata={
            "provider": "fake",
            "model": "executor-model",
            "provider_roles": [{"role": "executor", "provider": "fake", "model": "executor-model"}],
            "authorization": "Bearer secret-token",
            "api_key": "sk-test-secret",
            "provider_payload": {"messages": ["raw"]},
            "content": "secret body",
        },
    )

    sessions = await store.list_sessions()
    summary = await store.session_usage_summary(context.gateway_session_id)
    rendered = repr((sessions, summary, store))

    assert len(sessions) == 1
    assert summary is not None
    assert summary.usage_summary == {"total_tokens": 7}
    assert all(secret not in rendered for secret in ("secret-token", "sk-test-secret", "secret body", "raw prompt"))
    assert "authorization" not in rendered.lower()
    assert "provider_payload" not in rendered.lower()


@pytest.mark.asyncio
async def test_memory_store_evicts_oldest_without_evicting_reused_identity() -> None:
    store = MemorySessionStore(max_entries=2)
    first = await store.context_for_request({"thread_id": "thread-1"})
    await store.context_for_request({"thread_id": "thread-2"})
    reused = await store.context_for_request({"thread_id": "thread-1"})
    third = await store.context_for_request({"thread_id": "thread-3"})

    assert reused.gateway_session_id == first.gateway_session_id
    assert (await store.context_for(first.gateway_session_id)).gateway_session_id is None
    assert (await store.context_for(reused.gateway_session_id)).gateway_session_id is None
    assert (await store.context_for(third.gateway_session_id)).gateway_session_id == third.gateway_session_id
    assert len(await store.list_sessions()) == 2
