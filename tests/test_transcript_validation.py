from __future__ import annotations

import json
from pathlib import Path

import pytest

from llm_gateway_advisor.transcript import TranscriptValidationError, validate_advisor_history

FIXTURE_DIR = Path("tests/fixtures/multi_turn")


def _messages_from_fixture(name: str) -> list[dict[str, object]]:
    fixture = json.loads((FIXTURE_DIR / name).read_text())
    return fixture["messages"]


def test_valid_advisor_history_accepts_matching_tool_use_and_tool_result() -> None:
    messages = _messages_from_fixture("valid-advisor-session.json")

    validate_advisor_history(messages)


def test_orphan_tool_result_is_rejected_before_provider_call() -> None:
    messages = _messages_from_fixture("invalid-orphan-tool-result.json")

    with pytest.raises(TranscriptValidationError, match="orphan.*tool_result.*tool_use_id"):
        validate_advisor_history(messages)


def test_duplicate_tool_use_id_is_rejected_before_provider_call() -> None:
    messages = _messages_from_fixture("invalid-duplicate-tool-use-id.json")

    with pytest.raises(TranscriptValidationError, match="duplicate.*tool_use_id"):
        validate_advisor_history(messages)


def test_tool_result_before_tool_use_in_same_history_order_is_rejected() -> None:
    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": "toolu_late",
                    "content": [{"type": "text", "text": "too early"}],
                }
            ],
        },
        {
            "role": "assistant",
            "content": [
                {"type": "tool_use", "id": "block_late", "name": "advisor", "tool_use_id": "toolu_late", "input": {}}
            ],
        },
    ]

    with pytest.raises(TranscriptValidationError, match="order.*tool_result.*tool_use"):
        validate_advisor_history(messages)


def test_tool_result_must_appear_in_user_message_content_block() -> None:
    messages = [
        {
            "role": "assistant",
            "content": [
                {"type": "tool_use", "id": "block_1", "name": "advisor", "tool_use_id": "toolu_1", "input": {}}
            ],
        },
        {
            "role": "assistant",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": "toolu_1",
                    "content": [{"type": "text", "text": "wrong role"}],
                }
            ],
        },
    ]

    with pytest.raises(TranscriptValidationError, match="invalid.*content block order.*tool_result"):
        validate_advisor_history(messages)
