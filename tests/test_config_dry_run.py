from __future__ import annotations

from pathlib import Path

import pytest

from llm_gateway_advisor.config.settings import Settings, load_settings


def _settings(**overrides: object) -> Settings:
    data: dict[str, object] = {
        "ingress": {"auth_header_allowlist": ["authorization", "anthropic-version"]},
        "routes": {
            "glm51-with-gpt55-advisor": {
                "executor": {"provider": "provider1", "model": "glm-5.1"},
                "advisor": {"provider": "provider3", "model": "claude-opus-4-8"},
            }
        },
        "providers": {
            "provider1": {
                "enabled": True,
                "adapter": "anthropic",
                "api_key_env": "ANTHROPIC_API_KEY",
                "base_url": "https://api.anthropic.com",
            },
            "provider3": {
                "enabled": True,
                "adapter": "anthropic",
                "api_key_env": "ANTHROPIC_API_KEY",
                "base_url": "https://api.anthropic.com",
            },
        },
    }
    data.update(overrides)
    return Settings(**data)


def _validate(settings: Settings) -> list[str]:
    from llm_gateway_advisor.config.validate import validate_settings

    return validate_settings(settings)


@pytest.mark.parametrize("schema_mode", ["behavioral", "high_fidelity"])
def test_validation_reports_selected_advisor_schema_mode(schema_mode: str) -> None:
    diagnostics = _validate(_settings(advisor={"schema_mode": schema_mode}))

    assert f"advisor schema mode: {schema_mode}" in diagnostics


    settings = _settings()
    object.__setattr__(settings.budget, "enforcement_enabled", True)

    from llm_gateway_advisor.config.validate import ConfigValidationError

    with pytest.raises(ConfigValidationError) as exc_info:
        _validate(settings)

    assert "budget.max_session_tokens" in str(exc_info.value)
    assert "positive" in str(exc_info.value)


def test_example_config_validates_successfully() -> None:
    settings = load_settings(Path("config/gateway.example.yaml"))

    diagnostics = _validate(settings)

    assert diagnostics
    assert any("route aliases" in diagnostic for diagnostic in diagnostics)
    assert any("usage metadata" in diagnostic for diagnostic in diagnostics)


@pytest.mark.parametrize("role", ["executor", "advisor"])
def test_validation_rejects_unknown_route_provider(role: str) -> None:
    route = {
        "executor": {"provider": "provider1", "model": "glm-5.1"},
        "advisor": {"provider": "provider3", "model": "claude-opus-4-8"},
    }
    route[role] = {"provider": "missing-provider", "model": "missing-model"}
    settings = _settings(routes={"glm51-with-gpt55-advisor": route})

    from llm_gateway_advisor.config.validate import ConfigValidationError

    with pytest.raises(ConfigValidationError) as exc_info:
        _validate(settings)

    message = str(exc_info.value)
    assert "glm51-with-gpt55-advisor" in message
    assert "missing-provider" in message
    assert "unknown provider" in message


def test_validation_rejects_disabled_route_provider() -> None:
    settings = _settings(
        providers={
            "provider1": {
                "enabled": True,
                "adapter": "anthropic",
                "base_url": "https://api.anthropic.com",
            },
            "provider3": {
                "enabled": False,
                "adapter": "anthropic",
                "base_url": "https://api.anthropic.com",
            },
        }
    )

    from llm_gateway_advisor.config.validate import ConfigValidationError

    with pytest.raises(ConfigValidationError) as exc_info:
        _validate(settings)

    assert "provider3" in str(exc_info.value)
    assert "disabled provider" in str(exc_info.value)


def test_validation_rejects_unsupported_adapter_type() -> None:
    settings = _settings(
        providers={
            "provider1": {"enabled": True, "adapter": "anthropic", "base_url": "https://api.anthropic.com"},
            "provider3": {"enabled": True, "adapter": "surprise", "base_url": "https://api.example.com"},
        }
    )

    from llm_gateway_advisor.config.validate import ConfigValidationError

    with pytest.raises(ConfigValidationError) as exc_info:
        _validate(settings)

    assert "provider3" in str(exc_info.value)
    assert "unsupported adapter" in str(exc_info.value)
    assert "surprise" in str(exc_info.value)


@pytest.mark.parametrize("base_url", ["api.example.com", "https://", "ftp://api.example.com"])
def test_validation_rejects_malformed_non_local_base_url(base_url: str) -> None:
    settings = _settings(
        providers={
            "provider1": {"enabled": True, "adapter": "anthropic", "base_url": base_url},
            "provider3": {"enabled": True, "adapter": "anthropic", "base_url": "https://api.anthropic.com"},
        }
    )

    from llm_gateway_advisor.config.validate import ConfigValidationError

    with pytest.raises(ConfigValidationError) as exc_info:
        _validate(settings)

    assert "provider1" in str(exc_info.value)
    assert "base_url" in str(exc_info.value)


@pytest.mark.parametrize("base_url", ["http://localhost:8000", "http://127.0.0.1:8000", "https://api.example.com/v1"])
def test_validation_accepts_local_and_https_base_urls(base_url: str) -> None:
    settings = _settings(
        providers={
            "provider1": {"enabled": True, "adapter": "anthropic", "base_url": base_url},
            "provider3": {"enabled": True, "adapter": "anthropic", "base_url": "https://api.anthropic.com"},
        }
    )

    assert _validate(settings)


def test_validation_rejects_invalid_header_allowlist_names() -> None:
    settings = _settings(ingress={"auth_header_allowlist": ["authorization", "Bad Header"]})

    from llm_gateway_advisor.config.validate import ConfigValidationError

    with pytest.raises(ConfigValidationError) as exc_info:
        _validate(settings)

    assert "auth_header_allowlist" in str(exc_info.value)
    assert "Bad Header" in str(exc_info.value)


def test_validation_rejects_duplicate_normalized_header_allowlist_names() -> None:
    settings = _settings(ingress={"auth_header_allowlist": ["Authorization", "authorization"]})

    from llm_gateway_advisor.config.validate import ConfigValidationError

    with pytest.raises(ConfigValidationError) as exc_info:
        _validate(settings)

    assert "duplicate" in str(exc_info.value)
    assert "authorization" in str(exc_info.value)


def test_validation_diagnostics_redact_secret_values() -> None:
    settings = _settings(
        providers={
            "provider1": {
                "enabled": True,
                "adapter": "anthropic",
                "base_url": "https://api.example.com?api_key=sk-test-secret",
            },
            "provider3": {"enabled": True, "adapter": "anthropic", "base_url": "https://api.anthropic.com"},
        }
    )

    from llm_gateway_advisor.config.validate import ConfigValidationError

    with pytest.raises(ConfigValidationError) as exc_info:
        _validate(settings)

    message = str(exc_info.value)
    assert "base_url" in message
    assert "[REDACTED]" in message
    assert "sk-test-secret" not in message


def test_validation_does_not_construct_adapters_or_call_network(monkeypatch: pytest.MonkeyPatch) -> None:
    from llm_gateway_advisor.adapters.anthropic import AnthropicAdapter
    from llm_gateway_advisor.adapters.openai_compatible import OpenAICompatibleAdapter

    def forbidden(*args: object, **kwargs: object) -> object:
        raise AssertionError("dry-run validation must not construct adapters or call provider networks")

    monkeypatch.setattr(AnthropicAdapter, "from_config", forbidden)
    monkeypatch.setattr(OpenAICompatibleAdapter, "from_config", forbidden)
    monkeypatch.setattr(AnthropicAdapter, "complete", forbidden)
    monkeypatch.setattr(AnthropicAdapter, "stream", forbidden)
    monkeypatch.setattr(OpenAICompatibleAdapter, "complete", forbidden)
    monkeypatch.setattr(OpenAICompatibleAdapter, "stream", forbidden)

    assert _validate(_settings())


def test_cli_validate_config_reports_safe_actionable_failure(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from llm_gateway_advisor.cli import main

    config_path = tmp_path / "gateway.yaml"
    config_path.write_text(
        """
routes:
  bad-alias:
    executor:
      provider: provider1
      model: glm-5.1
    advisor:
      provider: missing-provider
      model: gpt-5.5
providers:
  provider1:
    enabled: true
    adapter: anthropic
    base_url: https://api.example.com?api_key=sk-test-secret
""".strip(),
        encoding="utf-8",
    )

    exit_code = main(["validate-config", str(config_path)])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "missing-provider" in captured.err
    assert "unknown provider" in captured.err
    assert "sk-test-secret" not in captured.err
