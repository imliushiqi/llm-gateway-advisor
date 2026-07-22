"""Backward-compatible synchronous session ledger surface."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from llm_gateway_advisor.ledger.base import LedgerContext, provider_roles_from_metadata, safe_provider_metadata
from llm_gateway_advisor.ledger.memory import LedgerEntry, MemorySessionStore


class SessionLedger(MemorySessionStore):
    """Legacy synchronous adapter preserving the v1 public contract."""

    def context_for_request(
        self,
        metadata_identity: Mapping[str, Any] | None,
        inbound_headers: Mapping[str, Any] | None = None,
    ) -> LedgerContext:
        del inbound_headers
        if self.lookup_key(metadata_identity) is None:
            return LedgerContext()
        return LedgerContext(entry=self.resolve_or_create(metadata_identity), stateless_path=False)

    def context_for(self, gateway_session_id: str | None) -> LedgerContext:
        if gateway_session_id is None:
            return LedgerContext()
        entry = self._entries_by_session_id.get(gateway_session_id)
        if entry is None:
            return LedgerContext()
        return LedgerContext(entry=entry, stateless_path=False)

    def append_finalized(
        self,
        session_id: str | None,
        transcript: Mapping[str, Any],
        usage_summary: Mapping[str, Any],
        advisor_correlations: Sequence[Mapping[str, Any]] | None = None,
        provider_metadata: Mapping[str, Any] | None = None,
    ) -> None:
        context = self.context_for(session_id)
        if context.entry is None:
            return
        context.entry.record_turn(
            transcript,
            usage_summary,
            provider_roles_from_metadata(provider_metadata or {}),
            advisor_correlations=advisor_correlations,
            provider_metadata=provider_metadata,
        )


def metadata_identity_from_body(
    body: Mapping[str, Any],
    metadata_fields: Sequence[str],
    user_fields: Sequence[str],
) -> dict[str, str]:
    """Extract configured request body metadata and user identifier fields."""

    identity: dict[str, str] = {}
    metadata = body.get("metadata")
    if isinstance(metadata, Mapping):
        for field_name in metadata_fields:
            _copy_scalar(identity, field_name, metadata.get(field_name))
    for field_name in user_fields:
        _copy_scalar(identity, field_name, body.get(field_name))
    return identity


def _copy_scalar(target: dict[str, str], key: str, value: Any) -> None:
    if value is None or isinstance(value, (dict, list, tuple, set)):
        return
    text = str(value).strip()
    if text:
        target[key] = text


_safe_provider_metadata = safe_provider_metadata
_provider_roles_from_metadata = provider_roles_from_metadata
