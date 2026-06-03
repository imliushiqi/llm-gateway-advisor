from __future__ import annotations

import json
from pathlib import Path
from typing import get_type_hints

from llm_gateway_advisor.transcript import (
    CanonicalContentBlock,
    CanonicalMessage,
    CanonicalTranscript,
    CorrelationId,
    build_transcript_from_messages,
)

FIXTURE_DIR = Path("tests/fixtures/multi_turn")


def _load_fixture(name: str) -> dict[str, object]:
    return json.loads((FIXTURE_DIR / name).read_text())


def test_canonical_transcript_models_preserve_required_fields() -> None:
    transcript_hints = get_type_hints(CanonicalTranscript)
    message_hints = get_type_hints(CanonicalMessage)
    block_hints = get_type_hints(CanonicalContentBlock)
    correlation_hints = get_type_hints(CorrelationId)

    for field in ["messages", "usage", "provider_metadata", "correlation_ids"]:
        assert field in transcript_hints
    for field in ["id", "role", "content", "stop_reason", "usage", "provider_metadata"]:
        assert field in message_hints
    for field in ["type", "text", "id", "tool_use_id", "data"]:
        assert field in block_hints
    for field in ["value", "source"]:
        assert field in correlation_hints


def test_build_transcript_preserves_roles_order_ids_usage_and_metadata() -> None:
    fixture = _load_fixture("valid-advisor-session.json")

    transcript = build_transcript_from_messages(
        fixture["messages"],
        provider="fake",
        provider_model="executor-model",
        request_id="req_gateway_1",
    )

    assert isinstance(transcript, CanonicalTranscript)
    assert [message.role for message in transcript.messages] == ["user", "assistant", "user"]
    assistant = transcript.messages[1]
    assert assistant.id == "msg_executor_1"
    assert assistant.stop_reason == "tool_use"
    assert [block.type for block in assistant.content] == ["text", "tool_use"]
    assert assistant.content[1].id == "block_tool_1"
    assert assistant.content[1].tool_use_id == "toolu_advisor_1"
    assert assistant.usage.raw_provider_usage == {"cache_read_input_tokens": 2}
    assert assistant.provider_metadata["provider"] == "fake"
    assert assistant.provider_metadata["model"] == "executor-model"


def test_build_transcript_sanitizes_top_level_provider_metadata() -> None:
    transcript = build_transcript_from_messages(
        [{"role": "user", "content": "hello"}],
        provider="fake",
        provider_model="executor-model",
        provider_metadata={
            "provider": "unsafe-provider",
            "model": "unsafe-model",
            "provider_roles": [{"role": "executor", "provider": "fake", "model": "executor-model"}],
            "authorization": "Bearer secret-token",
            "api_key": "sk-test-secret",
            "provider_payload": {"messages": ["raw"]},
            "content": "secret body",
        },
    )

    assert transcript.provider_metadata == {
        "provider": "unsafe-provider",
        "model": "unsafe-model",
        "provider_roles": [{"role": "executor", "provider": "fake", "model": "executor-model"}],
    }
    serialized = repr(transcript)
    assert "secret-token" not in serialized
    assert "sk-test-secret" not in serialized
    assert "provider_payload" not in serialized
    assert "secret body" not in serialized


def test_build_transcript_sanitizes_message_provider_metadata() -> None:
    transcript = build_transcript_from_messages(
        [
            {
                "role": "assistant",
                "content": "hello",
                "provider_metadata": {
                    "provider": "unsafe-provider",
                    "model": "unsafe-model",
                    "provider_roles": [{"role": "advisor", "provider": "fake", "model": "advisor-model"}],
                    "authorization": "Bearer secret-token",
                    "raw_headers": {"authorization": "Bearer secret-token"},
                },
            }
        ],
        provider="fake",
        provider_model="executor-model",
    )

    assert transcript.messages[0].provider_metadata == {
        "provider": "unsafe-provider",
        "model": "unsafe-model",
        "provider_roles": [{"role": "advisor", "provider": "fake", "model": "advisor-model"}],
    }


def test_missing_required_correlation_id_is_gateway_generated() -> None:
    fixture = _load_fixture("valid-advisor-session.json")

    transcript = build_transcript_from_messages(
        fixture["messages"],
        provider="fake",
        provider_model="executor-model",
    )

    request_id = transcript.correlation_ids["request_id"]
    assert isinstance(request_id, CorrelationId)
    assert request_id.value.startswith("gw_")
    assert request_id.source == "gateway_generated"


def test_client_correlation_id_source_is_preserved_when_present() -> None:
    fixture = _load_fixture("valid-advisor-session.json")

    transcript = build_transcript_from_messages(
        fixture["messages"],
        provider="fake",
        provider_model="executor-model",
        request_id="req_client_1",
    )

    assert transcript.correlation_ids["request_id"].value == "req_client_1"
    assert transcript.correlation_ids["request_id"].source == "client"
