"""Conversion helpers for canonical transcript state."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any
from uuid import uuid4

from llm_gateway_advisor.adapters.base import AdapterMessageRequest
from llm_gateway_advisor.transcript.models import (
    CanonicalContentBlock,
    CanonicalMessage,
    CanonicalTranscript,
    CanonicalUsage,
    CorrelationId,
)
from llm_gateway_advisor.transcript.validation import validate_advisor_history


def _safe_provider_roles(value: object) -> list[dict[str, str]]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return []
    roles: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, Mapping):
            continue
        safe_role = {
            key: role_value
            for key in ("role", "provider", "model")
            if isinstance((role_value := item.get(key)), str) and role_value
        }
        if safe_role:
            roles.append(safe_role)
    return roles



def _safe_provider_metadata(value: object) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        return {}
    metadata: dict[str, Any] = {}
    provider = value.get("provider")
    if isinstance(provider, str) and provider:
        metadata["provider"] = provider
    model = value.get("model")
    if isinstance(model, str) and model:
        metadata["model"] = model
    provider_roles = _safe_provider_roles(value.get("provider_roles"))
    if provider_roles:
        metadata["provider_roles"] = provider_roles
    return metadata



def _to_mapping(value: object) -> dict[str, Any]:
    if hasattr(value, "model_dump"):
        return value.model_dump(exclude_none=True)
    if isinstance(value, Mapping):
        return dict(value)
    return {}


def _usage_from_mapping(value: object) -> CanonicalUsage:
    if not isinstance(value, Mapping):
        return CanonicalUsage()
    return CanonicalUsage(
        input_tokens=value.get("input_tokens") if isinstance(value.get("input_tokens"), int) else None,
        output_tokens=value.get("output_tokens") if isinstance(value.get("output_tokens"), int) else None,
        total_tokens=value.get("total_tokens") if isinstance(value.get("total_tokens"), int) else None,
        raw_provider_usage=value.get("raw_provider_usage") if isinstance(value.get("raw_provider_usage"), Mapping) else None,
        cost_metadata=value.get("cost_metadata") if isinstance(value.get("cost_metadata"), Mapping) else None,
    )


def _content_to_blocks(content: object) -> list[CanonicalContentBlock]:
    if isinstance(content, str):
        return [CanonicalContentBlock(type="text", text=content)]
    if not isinstance(content, Sequence):
        return []

    blocks: list[CanonicalContentBlock] = []
    for item in content:
        block = _to_mapping(item)
        block_type = block.get("type")
        if not isinstance(block_type, str):
            continue
        text = block.get("text") if isinstance(block.get("text"), str) else None
        block_id = block.get("id") if isinstance(block.get("id"), str) else None
        tool_use_id = block.get("tool_use_id") if isinstance(block.get("tool_use_id"), str) else None
        data = {key: value for key, value in block.items() if key not in {"type", "text", "id", "tool_use_id"}}
        blocks.append(
            CanonicalContentBlock(
                type=block_type,
                text=text,
                id=block_id,
                tool_use_id=tool_use_id,
                data=data,
            )
        )
    return blocks


def _message_to_mapping(message: object) -> dict[str, Any]:
    return _to_mapping(message)


def _message_to_canonical(message: object, provider: str | None, provider_model: str | None) -> CanonicalMessage:
    raw = _message_to_mapping(message)
    metadata = _safe_provider_metadata(raw.get("provider_metadata"))
    if provider is not None:
        metadata.setdefault("provider", provider)
    if provider_model is not None:
        metadata.setdefault("model", provider_model)
    role = raw.get("role") if isinstance(raw.get("role"), str) else "user"
    return CanonicalMessage(
        id=raw.get("id") if isinstance(raw.get("id"), str) else None,
        role=role,
        content=_content_to_blocks(raw.get("content")),
        stop_reason=raw.get("stop_reason") if isinstance(raw.get("stop_reason"), str) else None,
        usage=_usage_from_mapping(raw.get("usage")),
        provider_metadata=metadata,
    )


def build_transcript_from_messages(
    messages: Sequence[object],
    *,
    request_id: str | None = None,
    usage: Mapping[str, Any] | None = None,
    provider_metadata: Mapping[str, Any] | None = None,
    provider: str | None = None,
    provider_model: str | None = None,
) -> CanonicalTranscript:
    """Build canonical transcript from ingress or fixture messages."""

    correlation_value = request_id or f"gw_{uuid4().hex}"
    correlation_source = "client" if request_id else "gateway_generated"
    metadata = _safe_provider_metadata(provider_metadata)
    if provider is not None:
        metadata.setdefault("provider", provider)
    if provider_model is not None:
        metadata.setdefault("model", provider_model)
    return CanonicalTranscript(
        messages=[_message_to_canonical(message, provider, provider_model) for message in messages],
        usage=_usage_from_mapping(usage),
        provider_metadata=metadata,
        correlation_ids={"request_id": CorrelationId(value=correlation_value, source=correlation_source)},
    )


def build_transcript_from_openai_messages(
    messages: Sequence[object],
    *,
    request_id: str | None = None,
) -> CanonicalTranscript:
    """Translate OpenAI chat messages into canonical transcript blocks."""

    canonical_messages: list[CanonicalMessage] = []
    for raw_message in messages:
        message = _to_mapping(raw_message)
        role = message.get("role")
        if not isinstance(role, str):
            continue

        if role == "tool":
            tool_call_id = message.get("tool_call_id")
            content = message.get("content")
            blocks = [
                CanonicalContentBlock(
                    type="tool_result",
                    tool_use_id=tool_call_id if isinstance(tool_call_id, str) else None,
                    data={"content": content} if isinstance(content, str) else {},
                )
            ]
            canonical_messages.append(CanonicalMessage(role="user", content=blocks))
            continue

        blocks: list[CanonicalContentBlock] = []
        content = message.get("content")
        if isinstance(content, str):
            blocks.append(CanonicalContentBlock(type="text", text=content))
        if role == "assistant":
            raw_tool_calls = message.get("tool_calls")
            if isinstance(raw_tool_calls, Sequence) and not isinstance(raw_tool_calls, (str, bytes)):
                for raw_tool_call in raw_tool_calls:
                    tool_call = _to_mapping(raw_tool_call)
                    function = _to_mapping(tool_call.get("function"))
                    tool_call_id = tool_call.get("id")
                    name = function.get("name")
                    arguments = function.get("arguments")
                    blocks.append(
                        CanonicalContentBlock(
                            type="tool_use",
                            id=tool_call_id if isinstance(tool_call_id, str) else None,
                            tool_use_id=tool_call_id if isinstance(tool_call_id, str) else None,
                            data={
                                **({"name": name} if isinstance(name, str) else {}),
                                **({"input": arguments} if isinstance(arguments, str) else {}),
                            },
                        )
                    )
        canonical_messages.append(CanonicalMessage(role=role, content=blocks))

    transcript = CanonicalTranscript(
        messages=canonical_messages,
        correlation_ids={
            "request_id": CorrelationId(
                value=request_id or f"gw_{uuid4().hex}",
                source="client" if request_id else "gateway_generated",
            )
        },
    )
    validate_advisor_history(transcript)
    return transcript


def _block_to_mapping(block: CanonicalContentBlock) -> dict[str, Any]:
    raw = {"type": block.type, **dict(block.data)}
    if block.text is not None:
        raw["text"] = block.text
    if block.id is not None:
        raw["id"] = block.id
    if block.tool_use_id is not None:
        raw["tool_use_id"] = block.tool_use_id
    return raw


def _canonical_message_to_mapping(message: CanonicalMessage) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "role": message.role,
        "content": [_block_to_mapping(block) for block in message.content],
    }
    if message.id is not None:
        raw["id"] = message.id
    if message.stop_reason is not None:
        raw["stop_reason"] = message.stop_reason
    return raw


def transcript_to_adapter_request(
    transcript: CanonicalTranscript,
    *,
    client_model_alias: str,
    provider_model: str,
    system: str | Sequence[Mapping[str, Any]] | None,
    max_tokens: int | None,
    stream: bool,
    temperature: float | None,
    stop_sequences: Sequence[str] | None,
    forwarded_headers: Mapping[str, str] | None = None,
) -> AdapterMessageRequest:
    """Convert canonical transcript into an adapter request without route leakage."""

    request_id = transcript.correlation_ids["request_id"].value
    return AdapterMessageRequest(
        request_id=request_id,
        client_model_alias=client_model_alias,
        provider_model=provider_model,
        messages=[_canonical_message_to_mapping(message) for message in transcript.messages],
        system=system,
        max_tokens=max_tokens,
        stream=stream,
        temperature=temperature,
        stop_sequences=stop_sequences,
        forwarded_headers=dict(forwarded_headers or {}),
    )
