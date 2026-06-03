"""LangGraph checkpoint bridge for process-local gateway execution."""

from __future__ import annotations

from typing import Any


def create_checkpointer() -> Any:
    """Return a process-local LangGraph in-memory saver when available."""

    try:
        from langgraph.checkpoint.memory import InMemorySaver
    except ImportError:  # pragma: no cover - exercised only without LangGraph installed
        return None
    return InMemorySaver()
