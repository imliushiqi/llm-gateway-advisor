from __future__ import annotations

import json
from pathlib import Path
from typing import get_type_hints

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.usage.aggregation import BudgetMetadata, UsageAggregator, UsageRecord

FIXTURE_DIR = Path("tests/fixtures/multi_turn")
MISSING_USAGE_COPY = "Usage metadata is unavailable from this provider."


def _load_fixture() -> dict[str, object]:
    return json.loads((FIXTURE_DIR / "usage-executor-advisor.json").read_text())


def test_usage_record_and_budget_metadata_contract_fields() -> None:
    usage_hints = get_type_hints(UsageRecord)
    budget_hints = get_type_hints(BudgetMetadata)

    for field in ["role", "provider", "model", "usage", "usage_source", "cost_metadata", "cost_source", "raw_provider_usage"]:
        assert field in usage_hints
    for field in ["records", "total_input_tokens", "total_output_tokens", "total_tokens", "estimated_cost", "enforcement_enabled"]:
        assert field in budget_hints


def test_usage_aggregator_preserves_executor_and_advisor_role_records() -> None:
    fixture = _load_fixture()
    aggregator = UsageAggregator()

    for raw in fixture["records"][:2]:
        usage = raw["usage"]
        aggregator.record(
            role=raw["role"],
            provider=raw["provider"],
            model=raw["model"],
            usage=AdapterUsage(
                input_tokens=usage["input_tokens"],
                output_tokens=usage["output_tokens"],
                total_tokens=usage["total_tokens"],
                raw_provider_usage=usage["raw_provider_usage"],
                cost_metadata=raw["cost_metadata"],
            ),
        )

    summary = aggregator.to_budget_metadata()

    assert isinstance(summary, BudgetMetadata)
    assert [record.role for record in summary.records] == ["executor", "advisor"]
    assert [record.provider for record in summary.records] == ["fake-executor", "fake-advisor"]
    assert summary.total_input_tokens == 27
    assert summary.total_output_tokens == 15
    assert summary.total_tokens == 42
    assert summary.records[0].raw_provider_usage == {"cache_creation_input_tokens": 1}
    assert summary.enforcement_enabled is False


def test_missing_usage_and_unavailable_cost_are_marked_without_fabrication() -> None:
    fixture = _load_fixture()
    missing = fixture["records"][2]
    aggregator = UsageAggregator()

    aggregator.record(role=missing["role"], provider=missing["provider"], model=missing["model"], usage=None)
    summary = aggregator.to_budget_metadata()
    record = summary.records[0]

    assert record.role == "advisor"
    assert record.usage_source == "missing"
    assert record.cost_source == "unavailable"
    assert record.input_tokens is None
    assert record.output_tokens is None
    assert record.total_tokens is None
    assert record.missing_usage_message == MISSING_USAGE_COPY
    assert summary.total_tokens is None
    assert summary.estimated_cost is None


def test_available_usage_with_missing_cost_preserves_unavailable_cost_source() -> None:
    aggregator = UsageAggregator()

    aggregator.record(
        role="executor",
        provider="fake-executor",
        model="executor-model",
        usage=AdapterUsage(input_tokens=3, output_tokens=4, total_tokens=7, raw_provider_usage={"total_tokens": 7}),
    )
    record = aggregator.to_budget_metadata().records[0]

    assert record.usage_source == "provider"
    assert record.cost_source == "unavailable"
    assert record.raw_provider_usage == {"total_tokens": 7}
    assert record.cost_metadata is None
