from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from llm_gateway_advisor.config.resources import ConfigPathError, packaged_template_text, resolve_config_path
from llm_gateway_advisor.config.settings import load_settings


def _write_config(path: Path, *, route_name: str) -> Path:
    path.write_text(
        "\n".join(
            [
                "routes:",
                f"  {route_name}:",
                "    executor:",
                "      provider: executor",
                "      model: executor-model",
                "    advisor:",
                "      provider: advisor",
                "      model: advisor-model",
            ]
        ),
        encoding="utf-8",
    )
    return path


def test_packaged_template_is_checkout_independent_and_matches_approved_example() -> None:
    approved_template = Path("config/gateway.example.yaml").read_text(encoding="utf-8")

    assert packaged_template_text() == approved_template
    source = inspect.getsource(__import__("llm_gateway_advisor.config.resources", fromlist=["*"]))
    assert "importlib.resources" in source
    assert ".parents" not in source
    assert "tests/fixtures" not in source


def test_config_discovery_precedence_and_selected_missing_paths(tmp_path: Path) -> None:
    explicit = _write_config(tmp_path / "explicit.yaml", route_name="explicit")
    environment = _write_config(tmp_path / "environment.yaml", route_name="environment")
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    _write_config(cwd / "gateway.yaml", route_name="cwd")

    assert resolve_config_path(explicit, environ={"LLM_GATEWAY_CONFIG": str(environment)}, cwd=cwd) == explicit
    assert resolve_config_path(None, environ={"LLM_GATEWAY_CONFIG": str(environment)}, cwd=cwd) == environment
    assert resolve_config_path(None, environ={}, cwd=cwd) == cwd / "gateway.yaml"
    assert resolve_config_path(None, environ={}, cwd=tmp_path) is None

    invalid_cwd = tmp_path / "invalid-cwd"
    invalid_cwd.mkdir()
    (invalid_cwd / "gateway.yaml").mkdir()
    for explicit_path, environ, candidate_cwd, expected in (
        (tmp_path / "missing-explicit.yaml", {}, cwd, "explicit"),
        (None, {"LLM_GATEWAY_CONFIG": str(tmp_path / "missing-environment.yaml")}, cwd, "LLM_GATEWAY_CONFIG"),
        (None, {}, invalid_cwd, "gateway.yaml"),
    ):
        with pytest.raises(ConfigPathError, match=expected):
            resolve_config_path(explicit_path, environ=environ, cwd=candidate_cwd)


def test_load_settings_uses_resolver_and_packaged_template(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    selected = _write_config(tmp_path / "selected.yaml", route_name="selected")
    monkeypatch.setenv("LLM_GATEWAY_TOKEN", "token-from-environment")

    selected_settings = load_settings(selected)
    fallback_settings = load_settings(environ={}, cwd=tmp_path)

    assert "selected" in selected_settings.routes
    assert selected_settings.gateway_token == "token-from-environment"
    assert "glm51-with-gpt55-advisor" in fallback_settings.routes


def test_metadata_declares_runtime_yaml_and_console_entrypoint() -> None:
    metadata = Path("pyproject.toml").read_text(encoding="utf-8")

    assert 'llm-gateway-advisor = "llm_gateway_advisor.cli:main"' in metadata
    assert 'requires-python = ">=3.14"' in metadata
    assert '"PyYAML"' in metadata
    assert 'dev = ["pytest"]' in metadata
