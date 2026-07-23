from __future__ import annotations

import inspect
import subprocess
import sys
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
                "providers:",
                "  executor:",
                "    enabled: true",
                "    adapter: anthropic",
                "    base_url: https://api.example.com",
                "  advisor:",
                "    enabled: true",
                "    adapter: anthropic",
                "    base_url: https://api.example.com",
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


def test_init_creates_once_without_traceback(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from llm_gateway_advisor.cli import main

    target = tmp_path / "gateway.yaml"

    assert main(["init", str(target)]) == 0
    initial_bytes = target.read_bytes()
    assert initial_bytes == packaged_template_text().encode()

    assert main(["init", str(target)]) != 0
    captured = capsys.readouterr()
    assert target.read_bytes() == initial_bytes
    assert "already exists" in captured.err
    assert "traceback" not in (captured.out + captured.err).lower()


def test_normal_commands_accept_config_and_serve_constructs_real_app(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from llm_gateway_advisor import cli

    config = _write_config(tmp_path / "gateway.yaml", route_name="selected")
    captured: dict[str, object] = {}

    def fake_create_app(*, settings: object) -> object:
        captured["settings"] = settings
        return "application"

    def fake_run(app: object, *, host: str, port: int) -> None:
        captured.update(app=app, host=host, port=port)

    monkeypatch.setattr(cli, "create_app", fake_create_app)
    monkeypatch.setattr(cli.uvicorn, "run", fake_run)

    assert cli.main(["serve", "--config", str(config), "--host", "0.0.0.0", "--port", "9010"]) == 0
    assert captured["app"] == "application"
    assert captured["host"] == "0.0.0.0"
    assert captured["port"] == 9010
    assert "selected" in captured["settings"].routes  # type: ignore[union-attr]

    assert cli.main(["validate-config", "--config", str(config)]) == 0
    assert cli.main(["smoke", "--agent", "claude-code"]) == 0
    assert "fake" not in inspect.getsource(cli._serve)


def test_module_entrypoint_delegates_to_cli_help() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "llm_gateway_advisor", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "validate-config" in result.stdout
    assert "serve" in result.stdout
    assert "smoke" in result.stdout


    metadata = Path("pyproject.toml").read_text(encoding="utf-8")

    assert 'llm-gateway-advisor = "llm_gateway_advisor.cli:main"' in metadata
    assert 'requires-python = ">=3.14"' in metadata
    assert '"PyYAML"' in metadata
    assert 'dev = ["pytest"]' in metadata
