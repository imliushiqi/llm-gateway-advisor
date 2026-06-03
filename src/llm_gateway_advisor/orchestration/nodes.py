"""Small LangGraph node helpers for Phase 3 gateway orchestration."""

from __future__ import annotations

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.orchestration.state import GatewayState


def route_after_validation(state: GatewayState) -> str:
    """Route invalid state to finalization without provider calls."""

    if state.validation_errors:
        return "validation_errors"
    return "executor"


def _sum_usage_field(entries: list[object], field_name: str) -> int:
    total = 0
    for entry in entries:
        usage = entry.usage if hasattr(entry, "usage") else entry.get("usage") if isinstance(entry, dict) else None
        if not isinstance(usage, AdapterUsage):
            continue
        value = getattr(usage, field_name)
        if isinstance(value, int):
            total += value
    return total


def _entry_role(entry: object) -> str | None:
    if hasattr(entry, "role") and isinstance(entry.role, str):
        return entry.role
    if isinstance(entry, dict) and isinstance(entry.get("role"), str):
        return entry["role"]
    return None


def usage_aggregation_node(state: GatewayState) -> GatewayState:
    """Aggregate executor/advisor usage into a compact summary."""

    return GatewayState(
        messages=state.messages,
        canonical_transcript=state.canonical_transcript,
        request_messages=state.request_messages,
        adapter_alias=state.adapter_alias,
        capability_errors=state.capability_errors,
        validation_errors=state.validation_errors,
        usage_entries=state.usage_entries,
        usage_summary={
            "input_tokens": _sum_usage_field(state.usage_entries, "input_tokens"),
            "output_tokens": _sum_usage_field(state.usage_entries, "output_tokens"),
            "total_tokens": _sum_usage_field(state.usage_entries, "total_tokens"),
            "roles": [role for role in (_entry_role(entry) for entry in state.usage_entries) if role is not None],
        },
        advisor_required=state.advisor_required,
        runtime=state.runtime,
    )
