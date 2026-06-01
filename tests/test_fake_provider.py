from __future__ import annotations

import pytest

from llm_gateway_advisor.adapters.base import AdapterMessageRequest, AdapterMessageResponse, ProviderAdapter
from llm_gateway_advisor.adapters.fake import FakeProviderAdapter


@pytest.mark.asyncio
async def test_fake_provider_adapter_implements_provider_adapter_complete_path(
    message_fixture_dir,
) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")

    assert isinstance(adapter, ProviderAdapter)
    response = await adapter.complete(
        AdapterMessageRequest(
            request_id="req_fixture",
            client_model_alias="glm51-with-gpt55-advisor",
            provider_model="fake-executor-model",
            messages=[
                {
                    "role": "user",
                    "content": [{"type": "text", "text": "Explain the project goal in one sentence."}],
                }
            ],
            max_tokens=128,
            stream=False,
        )
    )

    assert isinstance(response, AdapterMessageResponse)
    assert response.message_id == "msg_fixture_success_basic"
    assert response.role == "assistant"
    assert response.content_blocks[0].type == "text"
    assert response.content_blocks[0].text == (
        "The gateway coordinates executor and advisor model calls behind an "
        "Anthropic-compatible local API."
    )
    assert response.stop_reason == "end_turn"
    assert response.stop_sequence is None
    assert response.usage.input_tokens == 12
    assert response.usage.output_tokens == 16
    assert adapter.call_count == 1


def test_fake_provider_replays_fixture_ids_without_network_calls(message_fixture_dir) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="provider_error_normalized")

    assert adapter.fixture_id == "provider_error_normalized"
    assert adapter.network_calls == 0
    normalized = adapter.normalize_error(Exception("upstream_overloaded"))
    assert normalized.kind == "provider_unavailable"
    assert normalized.status_code == 503
    assert normalized.retryable is True
    assert normalized.provider_code == "upstream_overloaded"
    assert adapter.network_calls == 0
