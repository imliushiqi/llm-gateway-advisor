"""Role-level usage aggregation without fabricated costs."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from llm_gateway_advisor.adapters.base import AdapterUsage

MISSING_USAGE_MESSAGE = "Usage metadata is unavailable from this provider."


@dataclass(frozen=True, slots=True)
class UsageRecord:
    """Provider usage metadata for one executor or advisor call."""

    role: str
    provider: str
    model: str
    usage: AdapterUsage | None = None
    usage_source: str = "provider"
    cost_metadata: Mapping[str, Any] | None = None
    cost_source: str = "unavailable"
    raw_provider_usage: Mapping[str, Any] | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    missing_usage_message: str | None = None


@dataclass(frozen=True, slots=True)
class UsageSummary:
    """Aggregated usage totals and role-level records."""

    records: Sequence[UsageRecord] = field(default_factory=tuple)
    total_input_tokens: int | None = None
    total_output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class BudgetMetadata:
    """Budget-control metadata hook with no hard enforcement."""

    records: Sequence[UsageRecord] = field(default_factory=tuple)
    total_input_tokens: int | None = None
    total_output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost: Mapping[str, Any] | None = None
    enforcement_enabled: bool = False


class UsageAggregator:
    """Collect executor and advisor usage while preserving missing metadata."""

    def __init__(self) -> None:
        self._records: list[UsageRecord] = []

    def add(
        self,
        role: str,
        provider: str,
        model: str,
        usage: AdapterUsage,
        usage_source: str = "provider",
    ) -> UsageRecord:
        cost_metadata = usage.cost_metadata
        record = UsageRecord(
            role=role,
            provider=provider,
            model=model,
            usage=usage,
            usage_source=usage_source,
            cost_metadata=cost_metadata,
            cost_source="provider" if cost_metadata is not None else "unavailable",
            raw_provider_usage=usage.raw_provider_usage,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            total_tokens=usage.total_tokens,
        )
        self._records.append(record)
        return record

    def add_missing(self, role: str, provider: str, model: str) -> UsageRecord:
        record = UsageRecord(
            role=role,
            provider=provider,
            model=model,
            usage=None,
            usage_source="missing",
            cost_source="unavailable",
            missing_usage_message=MISSING_USAGE_MESSAGE,
        )
        self._records.append(record)
        return record

    def record(
        self,
        role: str,
        provider: str,
        model: str,
        usage: AdapterUsage | None,
        usage_source: str = "provider",
    ) -> UsageRecord:
        if usage is None:
            return self.add_missing(role, provider, model)
        return self.add(role, provider, model, usage, usage_source=usage_source)

    def summary(self) -> UsageSummary:
        total_input = _sum_known(record.input_tokens for record in self._records)
        total_output = _sum_known(record.output_tokens for record in self._records)
        total = _sum_known(record.total_tokens for record in self._records)
        return UsageSummary(
            records=tuple(self._records),
            total_input_tokens=total_input,
            total_output_tokens=total_output,
            total_tokens=total,
            estimated_cost=None,
        )

    def to_budget_metadata(self) -> BudgetMetadata:
        summary = self.summary()
        return BudgetMetadata(
            records=summary.records,
            total_input_tokens=summary.total_input_tokens,
            total_output_tokens=summary.total_output_tokens,
            total_tokens=summary.total_tokens,
            estimated_cost=summary.estimated_cost,
            enforcement_enabled=False,
        )


def _sum_known(values: Sequence[int | None] | object) -> int | None:
    items = tuple(values)
    if not items or any(value is None for value in items):
        return None
    return sum(value for value in items if value is not None)
