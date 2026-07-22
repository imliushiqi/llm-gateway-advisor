from __future__ import annotations

from dataclasses import FrozenInstanceError, fields, is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from llm_gateway_advisor.adapters.base import AdapterContentBlock, AdapterUsage
from llm_gateway_advisor.services.gateway import GatewayRequest, GatewayResponse, GatewayStreamEvent
from llm_gateway_advisor.transcript.conversion import build_transcript_from_messages


def test_gateway_request_exposes_protocol_neutral_execution_fields() -> None:
    hints = get_type_hints(GatewayRequest)

    for field_name in [
        "request_id",
        "client_model_alias",
        "transcript",
        "system",
        "max_tokens",
        "stream",
        "temperature",
        "stop_sequences",
        "forwarded_headers",
        "session_id",
    ]:
        assert field_name in hints


def test_gateway_response_carries_normalized_adapter_values() -> None:
    hints = get_type_hints(GatewayResponse)

    for field_name in ["message_id", "role", "content_blocks", "stop_reason", "stop_sequence", "usage"]:
        assert field_name in hints

    response = GatewayResponse(
        message_id="msg_123",
        role="assistant",
        content_blocks=[AdapterContentBlock(type="text", text="Hello")],
        stop_reason="end_turn",
        stop_sequence=None,
        usage=AdapterUsage(input_tokens=3, output_tokens=2),
    )

    assert response.content_blocks[0].text == "Hello"
    assert response.usage.input_tokens == 3


def test_gateway_stream_event_carries_normalized_stream_data() -> None:
    hints = get_type_hints(GatewayStreamEvent)

    for field_name in [
        "kind",
        "message_id",
        "block_index",
        "block_type",
        "delta",
        "tool_use_id",
        "stop_reason",
        "usage",
        "raw_event_ref",
    ]:
        assert field_name in hints

    event = GatewayStreamEvent(kind="content_block_delta", block_index=0, delta={"text": "Hello"})

    assert event.kind == "content_block_delta"
    assert event.delta == {"text": "Hello"}


@pytest.mark.parametrize(
    ("contract", "instance"),
    [
        (
            GatewayRequest,
            GatewayRequest(
                request_id="req_123",
                client_model_alias="test-model",
                transcript=build_transcript_from_messages([], request_id="req_123"),
            ),
        ),
        (
            GatewayResponse,
            GatewayResponse(
                message_id="msg_123",
                role="assistant",
                content_blocks=[],
                stop_reason=None,
                stop_sequence=None,
                usage=AdapterUsage(),
            ),
        ),
        (GatewayStreamEvent, GatewayStreamEvent(kind="message_start")),
    ],
)
def test_gateway_contracts_are_frozen_slotted_dataclasses(contract: type[object], instance: object) -> None:
    assert is_dataclass(contract)
    assert hasattr(contract, "__slots__")
    assert [field.name for field in fields(contract)]

    with pytest.raises(FrozenInstanceError):
        setattr(instance, "request_id", "mutated")


def test_gateway_contracts_do_not_import_anthropic_wire_types() -> None:
    source = Path("src/llm_gateway_advisor/services/gateway.py").read_text()
    imports = [
        line
        for line in source.splitlines()
        if line.startswith("import ") or line.startswith("from ")
    ]
    forbidden = [
        "llm_gateway_advisor.ingress.messages",
        "fastapi",
        "sse_starlette",
    ]

    assert not any(name in line for name in forbidden for line in imports)


def test_core_modules_other_than_legacy_messages_service_do_not_import_messages_ingress() -> None:
    core_directories = ["transcript", "orchestration", "usage", "ledger"]
    source_root = Path("src/llm_gateway_advisor")

    for directory in core_directories:
        for source_path in (source_root / directory).glob("*.py"):
            imports = [
                line
                for line in source_path.read_text().splitlines()
                if line.startswith("import ") or line.startswith("from ")
            ]
            assert not any("llm_gateway_advisor.ingress.messages" in line for line in imports), source_path
