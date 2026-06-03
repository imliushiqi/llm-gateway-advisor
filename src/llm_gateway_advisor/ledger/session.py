"""Process-local session ledger keyed by safe request body metadata."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class LedgerEntry:
    """Minimum safe process-local state for one gateway-owned session."""

    lookup_key: str
    gateway_session_id: str
    session_id_source: str = "gateway_generated"
    transcript_summary: Mapping[str, Any] | None = None
    usage_summary: Mapping[str, Any] | None = None
    advisor_correlations: Sequence[Mapping[str, Any]] = field(default_factory=tuple)
    provider_roles: Sequence[Mapping[str, Any]] = field(default_factory=tuple)
    provider_metadata: Mapping[str, Any] = field(default_factory=dict)

    def record_turn(
        self,
        transcript_summary: Mapping[str, Any],
        usage_summary: Mapping[str, Any],
        provider_roles: Sequence[Mapping[str, Any]] | None = None,
        *,
        advisor_correlations: Sequence[Mapping[str, Any]] | None = None,
        provider_metadata: Mapping[str, Any] | None = None,
        raw_headers: Mapping[str, Any] | None = None,
        raw_provider_payload: Mapping[str, Any] | None = None,
    ) -> None:
        """Append finalized safe state while ignoring raw secrets and raw payloads."""

        del raw_headers, raw_provider_payload
        self.transcript_summary = dict(transcript_summary)
        self.usage_summary = dict(usage_summary)
        self.provider_roles = [dict(role) for role in (provider_roles or ())]
        self.advisor_correlations = [dict(item) for item in (advisor_correlations or ())]
        self.provider_metadata = _safe_provider_metadata(provider_metadata or {})


@dataclass(frozen=True, slots=True)
class LedgerContext:
    """Resolved request ledger context."""

    entry: LedgerEntry | None = None
    stateless_path: bool = True

    @property
    def gateway_session_id(self) -> str | None:
        if self.entry is None:
            return None
        return self.entry.gateway_session_id

    def provider_headers(self) -> dict[str, str]:
        return {}

    def model_transcript_metadata(self) -> dict[str, str]:
        return {}


class SessionLedger:
    """Gateway-owned in-memory ledger scoped to the current process."""

    def __init__(self, max_entries: int = 1024) -> None:
        if max_entries <= 0:
            raise ValueError("max_entries must be greater than zero")
        self.max_entries = max_entries
        self.entries: dict[str, LedgerEntry] = {}
        self._entries_by_session_id: dict[str, LedgerEntry] = {}

    def resolve_or_create(self, metadata_identity: Mapping[str, Any] | None) -> LedgerEntry:
        lookup_key = self.lookup_key(metadata_identity)
        if lookup_key is None:
            raise ValueError("metadata identity is required to create a ledger entry")
        entry = self.entries.get(lookup_key)
        if entry is not None:
            return entry
        self._evict_oldest_if_needed()
        entry = LedgerEntry(lookup_key=lookup_key, gateway_session_id=f"gw_{uuid4().hex}")
        self.entries[lookup_key] = entry
        self._entries_by_session_id[entry.gateway_session_id] = entry
        return entry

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
        provider_roles = _provider_roles_from_metadata(provider_metadata or {})
        context.entry.record_turn(
            transcript,
            usage_summary,
            provider_roles,
            advisor_correlations=advisor_correlations,
            provider_metadata=provider_metadata,
        )

    @staticmethod
    def lookup_key(metadata_identity: Mapping[str, Any] | None) -> str | None:
        if not metadata_identity:
            return None
        parts = []
        for key, value in sorted(metadata_identity.items()):
            if value is None or isinstance(value, (dict, list, tuple, set)):
                continue
            text = str(value).strip()
            if text:
                parts.append(f"{key}={text}")
        if not parts:
            return None
        return "|".join(parts)

    def _evict_oldest_if_needed(self) -> None:
        if len(self.entries) < self.max_entries:
            return
        oldest_lookup_key = next(iter(self.entries))
        oldest_entry = self.entries.pop(oldest_lookup_key)
        self._entries_by_session_id.pop(oldest_entry.gateway_session_id, None)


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


def _safe_provider_metadata(metadata: Mapping[str, Any]) -> dict[str, Any]:
    safe: dict[str, Any] = {}
    provider = metadata.get("provider")
    if isinstance(provider, str) and provider:
        safe["provider"] = provider
    model = metadata.get("model")
    if isinstance(model, str) and model:
        safe["model"] = model
    roles = _provider_roles_from_metadata(metadata)
    if roles:
        safe["provider_roles"] = [dict(role) for role in roles]
    return safe


def _provider_roles_from_metadata(metadata: Mapping[str, Any]) -> tuple[Mapping[str, Any], ...]:
    roles = metadata.get("provider_roles")
    if not isinstance(roles, Sequence) or isinstance(roles, (str, bytes)):
        return ()
    return tuple(dict(role) for role in roles if isinstance(role, Mapping))
