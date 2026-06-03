from __future__ import annotations

import pytest

from llm_gateway_advisor.ledger.session import LedgerContext, LedgerEntry, SessionLedger


def test_session_ledger_resolve_or_create_reuses_body_metadata_identity() -> None:
    ledger = SessionLedger()
    metadata_identity = {"user_id": "user-123", "thread_id": "thread-456"}

    first = ledger.resolve_or_create(metadata_identity)
    second = ledger.resolve_or_create({"thread_id": "thread-456", "user_id": "user-123"})

    assert isinstance(first, LedgerEntry)
    assert isinstance(second, LedgerEntry)
    assert first is second
    assert first.gateway_session_id == second.gateway_session_id
    assert first.gateway_session_id.startswith("gw_")
    assert first.session_id_source == "gateway_generated"
    assert first.lookup_key == "thread_id=thread-456|user_id=user-123"


def test_absent_metadata_identity_uses_stateless_path_and_writes_nothing() -> None:
    ledger = SessionLedger()

    context = ledger.context_for_request(None)

    assert isinstance(context, LedgerContext)
    assert context.stateless_path is True
    assert context.entry is None
    assert ledger.entries == {}


def test_header_based_session_routing_is_rejected_by_contract() -> None:
    ledger = SessionLedger()

    context = ledger.context_for_request(
        metadata_identity=None,
        inbound_headers={"x-gateway-session-id": "external-session"},
    )

    assert context.stateless_path is True
    assert context.entry is None
    assert ledger.entries == {}


def test_ledger_entry_stores_minimum_safe_state_without_raw_secrets_or_headers() -> None:
    ledger = SessionLedger()
    entry = ledger.resolve_or_create({"user_id": "user-123", "thread_id": "thread-456"})
    entry.record_turn(
        transcript_summary={"message_count": 3, "tool_use_ids": ["toolu_advisor_1"]},
        usage_summary={"total_tokens": 42},
        provider_roles=[{"role": "executor", "provider": "fake", "model": "executor-model"}],
        raw_headers={"authorization": "Bearer secret", "x-gateway-session-id": "external-session"},
        raw_provider_payload={"api_key": "secret", "messages": ["raw"]},
    )

    assert entry.transcript_summary == {"message_count": 3, "tool_use_ids": ["toolu_advisor_1"]}
    assert entry.usage_summary == {"total_tokens": 42}
    assert entry.provider_roles == [{"role": "executor", "provider": "fake", "model": "executor-model"}]
    assert not hasattr(entry, "raw_headers")
    assert not hasattr(entry, "raw_provider_payload")
    assert "authorization" not in repr(entry).lower()
    assert "secret" not in repr(entry).lower()



def test_append_finalized_sanitizes_provider_metadata_before_storage() -> None:
    ledger = SessionLedger()
    entry = ledger.resolve_or_create({"user_id": "user-123", "thread_id": "thread-456"})

    ledger.append_finalized(
        entry.gateway_session_id,
        transcript={"message_count": 2},
        usage_summary={"total_tokens": 7},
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

    assert entry.provider_metadata == {
        "provider": "fake",
        "model": "executor-model",
        "provider_roles": [{"role": "executor", "provider": "fake", "model": "executor-model"}],
    }
    assert entry.provider_roles == [{"role": "executor", "provider": "fake", "model": "executor-model"}]
    assert "secret-token" not in repr(entry)
    assert "sk-test-secret" not in repr(entry)


def test_gateway_session_id_is_not_sent_to_provider_headers_or_model_transcript_fields() -> None:
    ledger = SessionLedger()
    context = ledger.context_for_request({"user_id": "user-123", "thread_id": "thread-456"})

    outbound_headers = context.provider_headers()
    model_transcript_fields = context.model_transcript_metadata()

    assert "x-gateway-session-id" not in outbound_headers
    assert "x-gateway-session-id" not in model_transcript_fields
    assert context.entry.gateway_session_id.startswith("gw_")


def test_session_ledger_rejects_non_positive_max_entries() -> None:
    with pytest.raises(ValueError, match="max_entries"):
        SessionLedger(max_entries=0)

    with pytest.raises(ValueError, match="max_entries"):
        SessionLedger(max_entries=-1)



def test_session_ledger_evicts_oldest_entry_when_max_entries_is_exceeded() -> None:
    ledger = SessionLedger(max_entries=2)
    first = ledger.resolve_or_create({"thread_id": "thread-1"})
    second = ledger.resolve_or_create({"thread_id": "thread-2"})
    third = ledger.resolve_or_create({"thread_id": "thread-3"})

    assert set(ledger.entries) == {"thread_id=thread-2", "thread_id=thread-3"}
    assert first.gateway_session_id not in ledger._entries_by_session_id
    assert ledger.context_for(first.gateway_session_id).entry is None
    assert ledger.context_for(second.gateway_session_id).entry is second
    assert ledger.context_for(third.gateway_session_id).entry is third



def test_session_ledger_reusing_identity_does_not_consume_capacity() -> None:
    ledger = SessionLedger(max_entries=2)
    first = ledger.resolve_or_create({"thread_id": "thread-1"})
    ledger.resolve_or_create({"thread_id": "thread-2"})

    reused = ledger.resolve_or_create({"thread_id": "thread-1"})

    assert reused is first
    assert len(ledger.entries) == 2
    assert set(ledger.entries) == {"thread_id=thread-1", "thread_id=thread-2"}
