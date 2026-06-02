from __future__ import annotations

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.orchestration.graph import build_gateway_graph
from llm_gateway_advisor.orchestration.nodes import route_after_validation, usage_aggregation_node
from llm_gateway_advisor.orchestration.state import GatewayRuntimeContext, GatewayState


def test_gateway_runtime_context_keeps_session_id_out_of_provider_headers_and_transcript() -> None:
    context = GatewayRuntimeContext(
        request_id="req_1",
        gateway_session_id="gw-session-1",
        outbound_headers={"anthropic-version": "2023-06-01"},
        provider_metadata={"model": "claude-sonnet-4-6"},
        advisor_metadata={"model": "claude-opus-4-6"},
    )

    assert context.gateway_session_id == "gw-session-1"
    assert "x-gateway-session-id" not in context.outbound_headers
    assert "gw-session-1" not in repr(context.provider_metadata)
    assert "gw-session-1" not in repr(context.advisor_metadata)


def test_gateway_state_tracks_validation_errors_and_usage_entries_separately() -> None:
    state = GatewayState(
        messages=[{"role": "user", "content": "hello"}],
        validation_errors=["tool_result without tool_use"],
        usage_entries=[],
        runtime=GatewayRuntimeContext(request_id="req_1", gateway_session_id="gw-session-1"),
    )

    assert state.validation_errors == ["tool_result without tool_use"]
    assert state.usage_entries == []
    assert state.runtime.gateway_session_id == "gw-session-1"


def test_validation_node_routes_errors_without_provider_call() -> None:
    state = GatewayState(
        messages=[],
        validation_errors=["duplicate tool_use_id"],
        usage_entries=[],
        runtime=GatewayRuntimeContext(request_id="req_1", gateway_session_id=None),
    )

    assert route_after_validation(state) == "validation_errors"


def test_validation_node_routes_valid_state_to_executor() -> None:
    state = GatewayState(
        messages=[{"role": "user", "content": "hello"}],
        validation_errors=[],
        usage_entries=[],
        runtime=GatewayRuntimeContext(request_id="req_1", gateway_session_id=None),
    )

    assert route_after_validation(state) == "executor"


def test_usage_aggregation_node_combines_executor_and_advisor_usage() -> None:
    state = GatewayState(
        messages=[],
        validation_errors=[],
        usage_entries=[
            {
                "role": "executor",
                "provider": "anthropic",
                "model": "claude-sonnet-4-6",
                "usage": AdapterUsage(input_tokens=2, output_tokens=3, total_tokens=5),
            },
            {
                "role": "advisor",
                "provider": "anthropic",
                "model": "claude-opus-4-6",
                "usage": AdapterUsage(input_tokens=7, output_tokens=11, total_tokens=18),
            },
        ],
        runtime=GatewayRuntimeContext(request_id="req_1", gateway_session_id="gw-session-1"),
    )

    updated = usage_aggregation_node(state)

    assert updated.usage_summary["input_tokens"] == 9
    assert updated.usage_summary["output_tokens"] == 14
    assert updated.usage_summary["total_tokens"] == 23
    assert updated.usage_summary["roles"] == ["executor", "advisor"]


def test_build_gateway_graph_exposes_expected_contract_nodes() -> None:
    graph = build_gateway_graph()

    assert set(graph.node_names) >= {"validate", "executor", "advisor", "usage", "final"}
    assert graph.entrypoint == "validate"
    assert graph.conditional_routes["validate"] == {
        "validation_errors": "final",
        "executor": "executor",
    }
