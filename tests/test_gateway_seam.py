from __future__ import annotations

import ast
from dataclasses import FrozenInstanceError, fields, is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from llm_gateway_advisor.adapters.base import AdapterContentBlock, AdapterError, AdapterMessageResponse, AdapterStreamEvent, AdapterUsage
from llm_gateway_advisor.adapters.fake import FakeProviderAdapter
from llm_gateway_advisor.adapters.registry import AdapterRegistry
from llm_gateway_advisor.config.settings import ProviderEndpoint, RouteConfig, Settings
from llm_gateway_advisor.services.advisor_schema import AdvisorSchemaMode, AdvisorSchemaPolicy
from llm_gateway_advisor.ingress.errors import (
    INVALID_TRANSCRIPT_ERROR,
    PROVIDER_CONTRACT_ERROR,
    PROVIDER_UNAVAILABLE,
    ROUTE_NOT_FOUND,
    UNSUPPORTED_FEATURE,
    GatewayError,
)
from llm_gateway_advisor.ledger.memory import MemorySessionStore
from llm_gateway_advisor.ledger.session import SessionLedger
from llm_gateway_advisor.services.gateway import GatewayRequest, GatewayResponse, GatewayStreamEvent, complete, stream
from llm_gateway_advisor.transcript.conversion import build_transcript_from_messages


def _if_test_names(source: str) -> set[str]:
    return {
        node.test.id
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.If) and isinstance(node.test, ast.Name)
    }


def test_gateway_keeps_one_mode_agnostic_orchestrator_dispatch() -> None:
    source_root = Path("src/llm_gateway_advisor")
    gateway_source = (source_root / "services/gateway.py").read_text()

    assert gateway_source.count("orchestrate_stream(") == 1
    assert len(list((source_root / "services").glob("*stream*.py"))) == 1
    for source_path in [
        source_root / "services/streaming.py",
        *(source_root / "adapters").glob("*.py"),
        *(source_root / "ledger").glob("*.py"),
        *(source_root / "ingress").glob("*.py"),
    ]:
        assert "high_fidelity" not in _if_test_names(source_path.read_text()), source_path


def test_gateway_request_exposes_protocol_neutral_execution_fields() -> None:
    assert [field.name for field in fields(GatewayRequest)] == [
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
        "client_tool_definitions",
        "tool_choice",
    ]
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
        "client_tool_definitions",
        "tool_choice",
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


def _gateway_settings() -> Settings:
    return Settings(
        routes={
            "gateway-alias": RouteConfig(
                executor=ProviderEndpoint(provider="fake", model="fake-executor-model"),
                advisor=ProviderEndpoint(provider="fake", model="fake-advisor-model"),
            )
        },
        providers={"fake": {"enabled": True, "adapter": "fake"}},
        gateway_token=None,
    )


def _gateway_request(messages: list[dict[str, object]] | None = None) -> GatewayRequest:
    return GatewayRequest(
        request_id="req_gateway",
        client_model_alias="gateway-alias",
        transcript=build_transcript_from_messages(messages or [{"role": "user", "content": "hello"}], request_id="req_gateway"),
        max_tokens=64,
    )


class RecordingRegistry(AdapterRegistry):
    def __init__(self, adapter: object) -> None:
        super().__init__(allowed_adapters={"fake"}, factories={"fake": lambda config: adapter})
        self.required: list[tuple[str, str]] = []

    async def require_capability(self, provider_name: str, settings: Settings, capability_name: str):
        self.required.append((provider_name, capability_name))
        return await super().require_capability(provider_name, settings, capability_name)


@pytest.mark.asyncio
async def test_complete_normalizes_response_after_registry_gated_adapter_call(message_fixture_dir: Path) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")
    registry = RecordingRegistry(adapter)

    response = await complete(_gateway_request(), _gateway_settings(), {}, adapter_registry=registry)

    assert response.content_blocks[0].text == "The gateway coordinates executor and advisor model calls behind an Anthropic-compatible local API."
    assert response.usage.input_tokens == 12
    assert response.usage.output_tokens == 16
    assert registry.required == [("fake", "supports_non_streaming_messages")]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("gateway_request", "registry", "adapter", "expected"),
    [
        (
            GatewayRequest(
                request_id="req_unknown",
                client_model_alias="unknown-alias",
                transcript=build_transcript_from_messages([], request_id="req_unknown"),
            ),
            None,
            None,
            (ROUTE_NOT_FOUND, 400, "req_unknown", None),
        ),
        (
            _gateway_request(
                [
                    {"role": "assistant", "content": [{"type": "tool_use", "tool_use_id": "tool_1"}]},
                    {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "tool_1"}]},
                    {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "tool_1"}]},
                ]
            ),
            None,
            None,
            (INVALID_TRANSCRIPT_ERROR, 400, "req_gateway", None),
        ),
    ],
)
async def test_complete_preserves_route_and_transcript_error_classification(
    gateway_request: GatewayRequest,
    registry: AdapterRegistry | None,
    adapter: object | None,
    expected: tuple[str, int, str, str | None],
) -> None:
    del adapter
    with pytest.raises(GatewayError) as captured:
        await complete(gateway_request, _gateway_settings(), {}, adapter_registry=registry)

    error = captured.value
    assert (error.error_type, error.status_code, error.request_id, error.provider_name) == expected


@pytest.mark.asyncio
async def test_complete_preserves_registry_and_adapter_error_classification(message_fixture_dir: Path) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="provider_error_normalized")
    registry = RecordingRegistry(adapter)

    with pytest.raises(GatewayError) as captured:
        await complete(_gateway_request(), _gateway_settings(), {}, adapter_registry=registry)

    error = captured.value
    assert (error.error_type, error.status_code, error.request_id, error.provider_name) == (
        PROVIDER_UNAVAILABLE,
        503,
        "req_gateway",
        "fake",
    )


@pytest.mark.asyncio
async def test_complete_rejects_missing_required_capability(message_fixture_dir: Path) -> None:
    class UnsupportedAdapter(FakeProviderAdapter):
        async def capabilities(self):
            capabilities = await super().capabilities()
            return capabilities.__class__(
                supports_non_streaming_messages=True,
                supports_streaming_messages=capabilities.supports_streaming_messages,
                supports_tool_use_blocks=capabilities.supports_tool_use_blocks,
                supports_usage_metadata=False,
                supports_error_normalization=capabilities.supports_error_normalization,
                provider_family=capabilities.provider_family,
            )

    adapter = UnsupportedAdapter(fixture_dir=message_fixture_dir)
    with pytest.raises(GatewayError) as captured:
        await complete(_gateway_request(), _gateway_settings(), {}, adapter_registry=RecordingRegistry(adapter))

    error = captured.value
    assert (error.error_type, error.status_code, error.request_id, error.provider_name) == (
        UNSUPPORTED_FEATURE,
        400,
        "req_gateway",
        "fake",
    )


@pytest.mark.asyncio
async def test_complete_rejects_provider_content_without_text(message_fixture_dir: Path) -> None:
    class NoTextAdapter(FakeProviderAdapter):
        async def complete(self, request):
            del request
            return AdapterMessageResponse(
                message_id="msg_no_text",
                role="assistant",
                content_blocks=[AdapterContentBlock(type="tool_use", data={"name": "advisor"})],
                stop_reason="end_turn",
                stop_sequence=None,
                usage=AdapterUsage(),
            )

    with pytest.raises(GatewayError) as captured:
        await complete(
            _gateway_request(),
            _gateway_settings(),
            {},
            adapter_registry=RecordingRegistry(NoTextAdapter(fixture_dir=message_fixture_dir)),
        )

    error = captured.value
    assert (error.error_type, error.status_code, error.request_id, error.provider_name) == (
        PROVIDER_CONTRACT_ERROR,
        502,
        "req_gateway",
        "fake",
    )


class RecordingSessionStore(MemorySessionStore):
    def __init__(self) -> None:
        super().__init__()
        self.append_calls: list[tuple[object, ...]] = []

    async def append_finalized(self, *args, **kwargs) -> None:
        self.append_calls.append(args)
        await super().append_finalized(*args, **kwargs)


@pytest.mark.asyncio
async def test_complete_awaits_one_terminal_store_append(message_fixture_dir: Path) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")
    ledger = RecordingSessionStore()
    session_id = (await ledger.context_for_request({"thread_id": "thread_123"})).gateway_session_id
    request = _gateway_request()
    request = GatewayRequest(
        request_id=request.request_id,
        client_model_alias=request.client_model_alias,
        transcript=request.transcript,
        max_tokens=request.max_tokens,
        session_id=session_id,
    )

    await complete(request, _gateway_settings(), {}, adapter_registry=RecordingRegistry(adapter), ledger=ledger)

    assert len(ledger.append_calls) == 1


@pytest.mark.asyncio
async def test_complete_finalizes_only_safe_ledger_metadata(message_fixture_dir: Path) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")
    ledger = MemorySessionStore()
    session_id = (await ledger.context_for_request({"thread_id": "thread_123"})).gateway_session_id
    assert session_id is not None
    request = GatewayRequest(
        request_id="req_gateway",
        client_model_alias="gateway-alias",
        transcript=build_transcript_from_messages([{"role": "user", "content": "hello"}], request_id="req_gateway"),
        max_tokens=64,
        forwarded_headers={"authorization": "Bearer secret"},
        session_id=session_id,
    )

    await complete(request, _gateway_settings(), {}, adapter_registry=RecordingRegistry(adapter), ledger=ledger)

    entry = (await ledger.context_for(session_id)).entry
    assert entry is not None
    assert entry.transcript_summary == {
        "message_count": 2,
        "assistant_message_id": "msg_fixture_success_basic",
        "stop_reason": "end_turn",
    }
    assert entry.usage_summary is not None
    assert entry.provider_roles == [{"role": "executor", "provider": "fake", "model": "fake-executor-model"}]
    assert "authorization" not in str(entry.transcript_summary)
    assert "secret" not in str(entry.usage_summary)


async def _gateway_stream_events() -> object:
    yield AdapterStreamEvent(event_type="message_start", message_id="msg_gateway_stream")
    yield AdapterStreamEvent(event_type="content_block_start", block_index=0, block_type="text")
    yield AdapterStreamEvent(event_type="content_block_delta", block_index=0, delta={"text": "Hello"})
    yield AdapterStreamEvent(event_type="content_block_stop", block_index=0, block_type="text")
    yield AdapterStreamEvent(event_type="message_stop", message_id="msg_gateway_stream", stop_reason="end_turn")


class GatewayStreamAdapter:
    async def capabilities(self):
        from llm_gateway_advisor.adapters.base import AdapterCapabilities

        return AdapterCapabilities(True, True, True, True, True, "fake")

    def stream(self, request):
        del request
        return _gateway_stream_events()

    async def complete(self, request):
        del request
        return AdapterMessageResponse(
            message_id="msg_advisor",
            role="assistant",
            content_blocks=[AdapterContentBlock(type="text", text="Advice")],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(input_tokens=1, output_tokens=2),
        )


class RecordingToolPolicyAdapter(GatewayStreamAdapter):
    def __init__(self) -> None:
        self.stream_calls = 0
        self.stream_request = None

    def stream(self, request):
        self.stream_calls += 1
        self.stream_request = request
        return super().stream(request)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("schema_mode", "expected_definition"),
    [
        (AdvisorSchemaMode.BEHAVIORAL, AdvisorSchemaPolicy().tool_definition()),
        (AdvisorSchemaMode.HIGH_FIDELITY, AdvisorSchemaPolicy(AdvisorSchemaMode.HIGH_FIDELITY).tool_definition()),
    ],
)
async def test_stream_appends_the_settings_policy_after_neutral_client_tools(
    schema_mode: AdvisorSchemaMode, expected_definition: dict[str, object]
) -> None:
    adapter = RecordingToolPolicyAdapter()
    request = GatewayRequest(
        request_id="req_client_tools",
        client_model_alias="gateway-alias",
        transcript=build_transcript_from_messages([{"role": "user", "content": "hello"}], request_id="req_client_tools"),
        client_tool_definitions=(
            {"type": "function", "function": {"name": "read_file", "parameters": {"type": "object"}}},
            {"type": "function", "function": {"name": "search_code", "parameters": {"type": "object"}}},
        ),
        tool_choice={"type": "function", "function": {"name": "read_file"}},
    )
    settings = _gateway_settings()
    settings.advisor.schema_mode = schema_mode

    events = [
        event
        async for event in await stream(request, settings, {}, adapter_registry=RecordingRegistry(adapter))
    ]

    assert events
    assert adapter.stream_calls == 1
    assert adapter.stream_request is not None
    assert adapter.stream_request.metadata["tools"] == [
        *request.client_tool_definitions,
        expected_definition,
    ]
    assert adapter.stream_request.metadata["tools"][-1]["name"] == "advisor"
    assert adapter.stream_request.metadata["tool_choice"] == {"type": "function", "function": {"name": "read_file"}}


@pytest.mark.asyncio
async def test_stream_merges_neutral_client_tools_with_the_reserved_advisor_tool() -> None:
    adapter = RecordingToolPolicyAdapter()
    request = GatewayRequest(
        request_id="req_client_tools",
        client_model_alias="gateway-alias",
        transcript=build_transcript_from_messages([{"role": "user", "content": "hello"}], request_id="req_client_tools"),
        client_tool_definitions=(
            {"type": "function", "function": {"name": "read_file", "parameters": {"type": "object"}}},
            {"type": "function", "function": {"name": "search_code", "parameters": {"type": "object"}}},
        ),
        tool_choice={"type": "function", "function": {"name": "read_file"}},
    )

    events = [
        event
        async for event in await stream(request, _gateway_settings(), {}, adapter_registry=RecordingRegistry(adapter))
    ]

    assert events
    assert adapter.stream_calls == 1
    assert adapter.stream_request is not None
    assert [tool["function"]["name"] if tool["type"] == "function" else tool["name"] for tool in adapter.stream_request.metadata["tools"]] == [
        "read_file",
        "search_code",
        "advisor",
    ]
    assert adapter.stream_request.metadata["tool_choice"] == {"type": "function", "function": {"name": "read_file"}}


@pytest.mark.asyncio
@pytest.mark.parametrize("schema_mode", list(AdvisorSchemaMode))
async def test_stream_rejects_client_advisor_tool_before_adapter_dispatch(schema_mode: AdvisorSchemaMode) -> None:
    adapter = RecordingToolPolicyAdapter()
    settings = _gateway_settings()
    settings.advisor.schema_mode = schema_mode
    request = GatewayRequest(
        request_id="req_reserved_tool",
        client_model_alias="gateway-alias",
        transcript=build_transcript_from_messages([{"role": "user", "content": "hello"}], request_id="req_reserved_tool"),
        client_tool_definitions=(
            {"type": "function", "function": {"name": "advisor", "parameters": {"type": "object"}}},
        ),
    )

    with pytest.raises(GatewayError) as captured:
        await stream(request, settings, {}, adapter_registry=RecordingRegistry(adapter))

    assert captured.value.error_type == INVALID_TRANSCRIPT_ERROR
    assert captured.value.status_code == 400
    assert adapter.stream_calls == 0


@pytest.mark.asyncio
async def test_complete_rejects_invalid_openai_tool_correlation_before_adapter_dispatch(message_fixture_dir: Path) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")
    request = GatewayRequest(
        request_id="req_orphan_tool_result",
        client_model_alias="gateway-alias",
        transcript=build_transcript_from_messages(
            [{"role": "user", "content": [{"type": "tool_result", "tool_use_id": "call_missing"}]}],
            request_id="req_orphan_tool_result",
        ),
    )

    with pytest.raises(GatewayError) as captured:
        await complete(request, _gateway_settings(), {}, adapter_registry=RecordingRegistry(adapter))

    assert captured.value.error_type == INVALID_TRANSCRIPT_ERROR


@pytest.mark.asyncio
async def test_stream_normalizes_adapter_events_through_gateway() -> None:
    adapter = GatewayStreamAdapter()
    events = [
        event
        async for event in await stream(
            _gateway_request(),
            _gateway_settings(),
            {},
            adapter_registry=RecordingRegistry(adapter),
        )
    ]

    assert [event.kind for event in events] == [
        "message_start",
        "content_block_start",
        "content_block_delta",
        "content_block_stop",
        "message_stop",
    ]
    assert events[2].delta == {"text": "Hello"}
    assert all(not hasattr(event, "event_type") for event in events)


@pytest.mark.asyncio
async def test_stream_gates_executor_and_advisor_capabilities_before_adapter_requests() -> None:
    adapter = GatewayStreamAdapter()
    registry = RecordingRegistry(adapter)

    events = [
        event
        async for event in await stream(
            _gateway_request(),
            _gateway_settings(),
            {},
            adapter_registry=registry,
        )
    ]

    assert events
    assert registry.required == [
        ("fake", "supports_streaming_messages"),
        ("fake", "supports_streaming_tool_use"),
        ("fake", "supports_non_streaming_messages"),
    ]


@pytest.mark.asyncio
async def test_stream_rejects_executor_without_streaming_tool_capability_before_dispatch() -> None:
    class NoStreamingToolAdapter(GatewayStreamAdapter):
        def __init__(self) -> None:
            self.stream_calls = 0

        async def capabilities(self):
            from llm_gateway_advisor.adapters.base import AdapterCapabilities

            return AdapterCapabilities(True, True, True, True, True, "fake", supports_streaming_tool_use=False)

        def stream(self, request):
            self.stream_calls += 1
            return super().stream(request)

    adapter = NoStreamingToolAdapter()

    with pytest.raises(GatewayError) as captured:
        await stream(_gateway_request(), _gateway_settings(), {}, adapter_registry=RecordingRegistry(adapter))

    assert captured.value.error_type == UNSUPPORTED_FEATURE
    assert adapter.stream_calls == 0


def test_gateway_owns_streaming_lifecycle_and_services_remain_wire_neutral() -> None:
    gateway_source = Path("src/llm_gateway_advisor/services/gateway.py").read_text()
    streaming_source = Path("src/llm_gateway_advisor/services/streaming.py").read_text()

    assert "orchestrate_stream" in gateway_source
    assert "llm_gateway_advisor.ingress" not in streaming_source
    assert "fastapi" not in streaming_source


    source = Path("src/llm_gateway_advisor/services/messages.py").read_text()
    assert "llm_gateway_advisor.ingress.messages" not in source
    assert "MessagesResponse" not in source
    assert "TextBlock" not in source
    assert "TokenUsage" not in source
