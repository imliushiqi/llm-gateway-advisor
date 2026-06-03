"""Structured logging helpers with conservative redaction."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import parse_qsl, urlsplit, urlunsplit

EVENT_REQUEST_START = "request.start"
EVENT_REQUEST_END = "request.end"
EVENT_PROVIDER_CALL_START = "provider.call.start"
EVENT_PROVIDER_CALL_END = "provider.call.end"
EVENT_ERROR = "error"
EVENT_ADVISOR_HOLD = "advisor.hold"
EVENT_ADVISOR_RESULT = "advisor.result"
EVENT_ADVISOR_RESUME = "advisor.resume"

SAFE_KEYS = {
    "request_id",
    "route_alias",
    "provider",
    "status_code",
    "error_type",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "event",
}
SENSITIVE_KEY_PARTS = {
    "authorization",
    "bearer",
    "api_key",
    "token",
    "secret",
    "prompt",
    "messages",
    "content",
    "request_body",
    "provider_payload",
}
SENSITIVE_QUERY_KEYS = {"api_key", "key", "token", "secret", "authorization"}
REDACTED = "[REDACTED]"


def get_logger(name: str = "llm_gateway_advisor") -> logging.Logger:
    """Return a logger suitable for structured event messages."""

    return logging.getLogger(name)


def _sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return lowered not in SAFE_KEYS and any(part in lowered for part in SENSITIVE_KEY_PARTS)


def _sensitive_query_key(key: str) -> bool:
    return key.lower() in SENSITIVE_QUERY_KEYS


def _sensitive_text(value: str) -> bool:
    lowered = value.lower()
    return "bearer " in lowered or "sk-" in lowered or "secret" in lowered


def _redact_url_query(value: str) -> str | None:
    parts = urlsplit(value)
    if not parts.scheme or not parts.netloc or not parts.query:
        return None
    query_parts = []
    changed = False
    for key, item in parse_qsl(parts.query, keep_blank_values=True):
        if _sensitive_query_key(key):
            query_parts.append(f"{key}={REDACTED}")
            changed = True
        else:
            query_parts.append(f"{key}={item}")
    if not changed:
        return None
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "&".join(query_parts), parts.fragment))


def redact_value(value: Any) -> Any:
    """Recursively redact secret-like values and raw prompt-bearing structures."""

    if isinstance(value, Mapping):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key)
            redacted[key_text] = REDACTED if _sensitive_key(key_text) else redact_value(item)
        return redacted
    if isinstance(value, str):
        redacted_url = _redact_url_query(value)
        if redacted_url is not None:
            return redacted_url
        return REDACTED if _sensitive_text(value) else value
    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray)):
        return [redact_value(item) for item in value]
    return value


def log_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    """Emit one JSON-serializable structured event with redacted fields."""

    safe_fields = {key: redact_value(value) for key, value in fields.items()}
    safe_fields["event"] = event
    logger.info(json.dumps(safe_fields, sort_keys=True, default=str))
