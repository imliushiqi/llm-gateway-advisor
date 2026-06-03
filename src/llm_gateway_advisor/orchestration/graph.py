"""Minimal graph contract for downstream Phase 3 wiring."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GatewayGraphContract:
    """Tiny inspectable graph descriptor for contract tests."""

    node_names: tuple[str, ...]
    entrypoint: str
    conditional_routes: dict[str, dict[str, str]]


def build_gateway_graph() -> GatewayGraphContract:
    """Return the planned LangGraph contract without provider coupling."""

    return GatewayGraphContract(
        node_names=("validate", "executor", "advisor", "usage", "final"),
        entrypoint="validate",
        conditional_routes={
            "validate": {
                "validation_errors": "final",
                "executor": "executor",
            }
        },
    )
