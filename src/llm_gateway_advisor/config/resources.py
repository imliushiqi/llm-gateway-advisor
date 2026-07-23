"""Installed-package resources and deterministic configuration discovery."""

from __future__ import annotations

import importlib.resources
from collections.abc import Mapping
from pathlib import Path


class ConfigPathError(ValueError):
    """Raised when a selected operator configuration path cannot be used safely."""


def packaged_template_text() -> str:
    """Return the gateway template bundled with this importable package."""

    return (
        importlib.resources.files("llm_gateway_advisor.resources")
        .joinpath("templates/gateway.example.yaml")
        .read_text(encoding="utf-8")
    )


def resolve_config_path(
    explicit: Path | None,
    *,
    environ: Mapping[str, str],
    cwd: Path,
) -> Path | None:
    """Select config by explicit, environment, cwd, then packaged-template precedence."""

    if explicit is not None:
        return _selected_regular_file(Path(explicit), "explicit --config")

    configured_path = environ.get("LLM_GATEWAY_CONFIG")
    if configured_path:
        return _selected_regular_file(Path(configured_path), "LLM_GATEWAY_CONFIG")

    cwd_candidate = cwd / "gateway.yaml"
    if cwd_candidate.exists():
        return _selected_regular_file(cwd_candidate, "gateway.yaml")
    return None


def _selected_regular_file(path: Path, source: str) -> Path:
    if not path.is_file():
        raise ConfigPathError(f"selected {source} path is not a regular file: {path}")
    return path
