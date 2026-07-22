"""Message ingress conversion helpers retained for streaming compatibility."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def _message_param_to_mapping(message: object) -> dict[str, object]:
    if hasattr(message, "model_dump"):
        return message.model_dump(exclude_none=True)
    if isinstance(message, Mapping):
        return dict(message)
    return {}


def _system_to_provider_value(system: object) -> object:
    if isinstance(system, list):
        return [item.model_dump(exclude_none=True) if hasattr(item, "model_dump") else item for item in system]
    return system
