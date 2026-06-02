"""Fixture-backed fake provider adapter."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from pathlib import Path
from typing import Any

from llm_gateway_advisor.adapters.base import (
    AdapterCapabilities,
    AdapterContentBlock,
    AdapterError,
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterStreamEvent,
    AdapterUsage,
)


class FakeProviderAdapter:
    """Replay checked-in message fixtures through the provider adapter boundary."""

    def __init__(
        self,
        fixture_dir: Path,
        fixture_id: str = "non_stream_text_minimal",
        provider_name: str = "fake-provider",
    ) -> None:
        self.fixture_dir = Path(fixture_dir)
        self.fixture_id = fixture_id
        self.provider_name = provider_name
        self.call_count = 0
        self.network_calls = 0

    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=True,
            supports_tool_use_blocks=True,
            supports_usage_metadata=True,
            supports_error_normalization=True,
            provider_family="fake",
        )

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        """Load exactly one fixture and return its normalized response."""

        self.call_count += 1
        fixture = self._load_fixture()
        behavior = fixture.get("provider_behavior")
        if not isinstance(behavior, Mapping):
            raise self.normalize_error(ValueError("fixture missing provider_behavior"))
        if "error" in behavior:
            raise self.normalize_error(behavior["error"])
        raw_response = behavior.get("response") or fixture.get("expected_output", {}).get("body")
        if not isinstance(raw_response, Mapping):
            raise self.normalize_error(ValueError("fixture missing response"))
        return self._response_from_raw(raw_response, request)

    async def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
        """Replay streaming events from the selected fixture."""

        del request
        fixture = self._load_fixture()
        behavior = fixture.get("provider_behavior")
        if not isinstance(behavior, Mapping):
            raise self.normalize_error(ValueError("fixture missing provider_behavior"))
        stream_events = behavior.get("stream_events")
        if not isinstance(stream_events, list):
            raise self.normalize_error(ValueError("fixture missing stream_events"))
        for raw_event in stream_events:
            if not isinstance(raw_event, Mapping):
                raise self.normalize_error(ValueError("fixture stream event must be an object"))
            event_name = raw_event.get("event")
            data = raw_event.get("data")
            if not isinstance(event_name, str) or not isinstance(data, Mapping):
                raise self.normalize_error(ValueError("fixture stream event missing event or data"))
            yield AdapterStreamEvent(
                event_type=event_name,
                message_id=data.get("message_id") if isinstance(data.get("message_id"), str) else None,
                block_index=data.get("block_index") if isinstance(data.get("block_index"), int) else None,
                block_type=data.get("block_type") if isinstance(data.get("block_type"), str) else None,
                delta=data,
                tool_use_id=data.get("tool_use_id") if isinstance(data.get("tool_use_id"), str) else None,
                stop_reason=data.get("stop_reason") if isinstance(data.get("stop_reason"), str) else None,
                usage=self.extract_usage(data.get("usage")),
                raw_event_ref=f"{self.fixture_id}:{raw_event.get('seq')}",
            )

    def extract_usage(self, raw: object) -> AdapterUsage:
        if not isinstance(raw, Mapping):
            return AdapterUsage()
        input_tokens = raw.get("input_tokens")
        output_tokens = raw.get("output_tokens")
        total_tokens = raw.get("total_tokens")
        if total_tokens is None and isinstance(input_tokens, int) and isinstance(output_tokens, int):
            total_tokens = input_tokens + output_tokens
        return AdapterUsage(
            input_tokens=input_tokens if isinstance(input_tokens, int) else None,
            output_tokens=output_tokens if isinstance(output_tokens, int) else None,
            total_tokens=total_tokens if isinstance(total_tokens, int) else None,
        )

    def normalize_error(self, error: Exception | object) -> AdapterError:
        provider_code = None
        status_code = 503
        retryable = True
        if isinstance(error, Mapping):
            provider_code_value = error.get("provider_code")
            provider_code = provider_code_value if isinstance(provider_code_value, str) else None
            status_value = error.get("provider_status")
            status_code = status_value if isinstance(status_value, int) else status_code
        else:
            text = str(error)
            if "upstream_overloaded" in text:
                provider_code = "upstream_overloaded"
        kind = "provider_unavailable" if status_code == 503 else "provider_contract_error"
        message = "Provider is temporarily unavailable." if kind == "provider_unavailable" else "Provider contract failure."
        return AdapterError(
            kind=kind,
            status_code=status_code,
            retryable=retryable,
            message=message,
            provider_code=provider_code,
            raw_error_ref=self.fixture_id,
        )

    def _load_fixture(self) -> Mapping[str, Any]:
        matches: list[Path] = []
        for path in sorted(self.fixture_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("fixture_id") == self.fixture_id:
                matches.append(path)
        if len(matches) != 1:
            raise self.normalize_error(ValueError(f"fixture_id not found or ambiguous: {self.fixture_id}"))
        return json.loads(matches[0].read_text(encoding="utf-8"))

    def _response_from_raw(
        self,
        raw_response: Mapping[str, Any],
        request: AdapterMessageRequest,
    ) -> AdapterMessageResponse:
        del request
        content = raw_response.get("content", [])
        blocks: list[AdapterContentBlock] = []
        if isinstance(content, list):
            for block in content:
                if isinstance(block, Mapping):
                    blocks.append(
                        AdapterContentBlock(
                            type=str(block.get("type", "text")),
                            text=block.get("text") if isinstance(block.get("text"), str) else None,
                            data={k: v for k, v in block.items() if k not in {"type", "text"}},
                        )
                    )
        if not blocks:
            raise self.normalize_error(ValueError("fixture response has no content blocks"))
        stop_reason = raw_response.get("stop_reason")
        if isinstance(stop_reason, Mapping):
            stop_reason = stop_reason.get("normalized")
        usage = self.extract_usage(raw_response.get("usage"))
        message_id = raw_response.get("id")
        role = raw_response.get("role")
        return AdapterMessageResponse(
            message_id=message_id if isinstance(message_id, str) else "msg_fixture",
            role=role if isinstance(role, str) else "assistant",
            content_blocks=blocks,
            stop_reason=stop_reason if isinstance(stop_reason, str) else None,
            stop_sequence=raw_response.get("stop_sequence") if isinstance(raw_response.get("stop_sequence"), str) else None,
            usage=usage,
            raw_response_ref=self.fixture_id,
        )
