"""Advisor transcript semantic validation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from llm_gateway_advisor.transcript.models import CanonicalMessage, CanonicalTranscript


class TranscriptValidationError(Exception):
    """Client-safe invalid transcript validation error."""

    error_type = "invalid_transcript"

    def __init__(self, reason: str, tool_use_id: str | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.tool_use_id = tool_use_id


def _message_to_mapping(message: object) -> Mapping[str, Any]:
    if isinstance(message, CanonicalMessage):
        return {
            "role": message.role,
            "content": [
                {"type": block.type, "tool_use_id": block.tool_use_id, **dict(block.data)}
                for block in message.content
            ],
        }
    if hasattr(message, "model_dump"):
        value = message.model_dump(exclude_none=True)
        return value if isinstance(value, Mapping) else {}
    if isinstance(message, Mapping):
        return message
    return {}


def _content_blocks(message: Mapping[str, Any]) -> Sequence[object]:
    content = message.get("content")
    if isinstance(content, str):
        return []
    if isinstance(content, Sequence):
        return content
    return []


def _block_to_mapping(block: object) -> Mapping[str, Any]:
    if hasattr(block, "model_dump"):
        value = block.model_dump(exclude_none=True)
        return value if isinstance(value, Mapping) else {}
    if isinstance(block, Mapping):
        return block
    return {}


def _iter_messages(transcript: CanonicalTranscript | Sequence[object]) -> Sequence[object]:
    if isinstance(transcript, CanonicalTranscript):
        return transcript.messages
    return transcript


def validate_advisor_history(transcript: CanonicalTranscript | Sequence[object]) -> None:
    """Reject invalid tool_use/tool_result history before provider calls."""

    seen_tool_uses: set[str] = set()
    consumed_tool_results: set[str] = set()
    for raw_message in _iter_messages(transcript):
        message = _message_to_mapping(raw_message)
        role = message.get("role")
        for raw_block in _content_blocks(message):
            block = _block_to_mapping(raw_block)
            block_type = block.get("type")
            tool_use_id = block.get("tool_use_id")
            if block_type == "tool_use":
                if not isinstance(tool_use_id, str) or not tool_use_id:
                    continue
                if tool_use_id in seen_tool_uses:
                    raise TranscriptValidationError(
                        f"duplicate tool_use_id {tool_use_id}",
                        tool_use_id=tool_use_id,
                    )
                seen_tool_uses.add(tool_use_id)
            elif block_type == "tool_result":
                if role != "user":
                    raise TranscriptValidationError(
                        "invalid content block order: tool_result must appear in a user message",
                        tool_use_id=tool_use_id if isinstance(tool_use_id, str) else None,
                    )
                if not isinstance(tool_use_id, str) or tool_use_id not in seen_tool_uses:
                    raise TranscriptValidationError(
                        f"order violation: orphan tool_result before matching tool_use for tool_use_id {tool_use_id}",
                        tool_use_id=tool_use_id if isinstance(tool_use_id, str) else None,
                    )
                if tool_use_id in consumed_tool_results:
                    raise TranscriptValidationError(
                        f"duplicate tool_result for tool_use_id {tool_use_id}",
                        tool_use_id=tool_use_id,
                    )
                consumed_tool_results.add(tool_use_id)
