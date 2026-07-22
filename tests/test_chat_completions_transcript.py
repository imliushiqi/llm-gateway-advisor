from __future__ import annotations

import json
from pathlib import Path

import pytest

from llm_gateway_advisor.transcript.conversion import (
    build_transcript_from_openai_messages,
    transcript_to_adapter_request,
)
from llm_gateway_advisor.transcript.validation import TranscriptValidationError


_FIXTURE_PATH = Path("tests/fixtures/chat_completions/request.tool-round-trip.json")


def _fixture() -> dict[str, object]:
    return json.loads(_FIXTURE_PATH.read_text())


def test_openai_tool_history_round_trips_through_canonical_adapter_messages() -> None:
    fixture = _fixture()
    transcript = build_transcript_from_openai_messages(fixture["messages"], request_id="req_openai_tools")

    assistant = transcript.messages[1]
    assert assistant.role == "assistant"
    assert [(block.id, block.tool_use_id, block.data) for block in assistant.content] == [
        ("call_read", "call_read", {"name": "read_file", "input": "{\"path\":\"README"}),
        ("call_search", "call_search", {"name": "search_code", "input": "{\"query\":\"gateway\"}"}),
    ]

    adapter_request = transcript_to_adapter_request(
        transcript,
        client_model_alias="gateway-alias",
        provider_model="provider-model",
        system=None,
        max_tokens=64,
        stream=True,
        temperature=None,
        stop_sequences=None,
    )

    assert adapter_request.messages[1] == {
        "role": "assistant",
        "content": [
            {
                "type": "tool_use",
                "id": "call_read",
                "tool_use_id": "call_read",
                "name": "read_file",
                "input": "{\"path\":\"README",
            },
            {
                "type": "tool_use",
                "id": "call_search",
                "tool_use_id": "call_search",
                "name": "search_code",
                "input": "{\"query\":\"gateway\"}",
            },
        ],
    }
    assert adapter_request.messages[2]["role"] == "user"
    assert adapter_request.messages[2]["content"] == [
        {"type": "tool_result", "tool_use_id": "call_read", "content": "README.md contents"}
    ]
    assert adapter_request.messages[3]["content"] == [
        {
            "type": "tool_result",
            "tool_use_id": "call_search",
            "content": "src/llm_gateway_advisor/services/gateway.py",
        }
    ]


@pytest.mark.parametrize("case_name", ["orphan_tool_result", "duplicate_tool_result"])
def test_openai_tool_history_rejects_invalid_tool_result_correlation(case_name: str) -> None:
    fixture = _fixture()

    with pytest.raises(TranscriptValidationError):
        build_transcript_from_openai_messages(fixture["invalid_cases"][case_name], request_id="req_invalid_openai_tools")
