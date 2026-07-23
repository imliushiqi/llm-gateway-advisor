import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import AdvisorConfig, BudgetConfig, LedgerConfig, Settings, load_settings


def test_budget_config_defaults_off_and_requires_positive_limit_when_enabled() -> None:
    settings = Settings()

    assert settings.budget.enforcement_enabled is False
    assert settings.budget.max_session_tokens is None
    assert BudgetConfig(enforcement_enabled=True, max_session_tokens=2_000).max_session_tokens == 2_000

    with pytest.raises(ValidationError):
        BudgetConfig(enforcement_enabled=True)
    with pytest.raises(ValidationError):
        BudgetConfig(enforcement_enabled=True, max_session_tokens=0)
    with pytest.raises(ValidationError):
        BudgetConfig(enforcement_enabled=True, max_session_tokens=1_000_000_001)


def test_advisor_config_defaults_behavioral_and_rejects_unknown_modes() -> None:
    settings = Settings()

    assert settings.advisor.schema_mode == "behavioral"
    assert AdvisorConfig(schema_mode="high_fidelity").schema_mode == "high_fidelity"
    with pytest.raises(ValidationError):
        AdvisorConfig(schema_mode="unsupported")
    with pytest.raises(ValidationError):
        Settings(advisor={"schema_mode": "unsupported"})


def test_ledger_config_defaults_to_sqlite_and_validates_backend(tmp_path: Path) -> None:
    config = LedgerConfig()

    assert config.backend == "sqlite"
    assert config.database_path.is_absolute()
    assert config.database_path.name == "ledger.db"
    assert LedgerConfig(backend="memory", database_path=tmp_path / "memory.db").backend == "memory"
    with pytest.raises(ValidationError):
        LedgerConfig(backend="unsupported")


    settings = Settings(
        routes={
            "glm51-with_gpt55.advisor": {
                "executor": {"provider": "provider1", "model": "glm-5.1"},
                "advisor": {"provider": "provider2", "model": "gpt-5.5"},
            }
        }
    )

    route = settings.resolve_route("glm51-with_gpt55.advisor")

    assert route.executor.provider == "provider1"
    assert route.executor.model == "glm-5.1"
    assert route.advisor.provider == "provider2"
    assert route.advisor.model == "gpt-5.5"


@pytest.mark.parametrize("alias", ["exec@glm", "exec#advisor", "UpperCase"])
def test_aliases_reject_reserved_or_uppercase_characters(alias):
    with pytest.raises(ValidationError):
        Settings(
            routes={
                alias: {
                    "executor": {"provider": "provider1", "model": "glm-5.1"},
                    "advisor": {"provider": "provider2", "model": "gpt-5.5"},
                }
            }
        )


def test_gateway_token_is_optional_and_reads_environment(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_TOKEN", raising=False)
    assert Settings().gateway_token is None

    monkeypatch.setenv("LLM_GATEWAY_TOKEN", "local-secret")
    assert Settings().gateway_token == "local-secret"


def test_load_settings_reads_example_config_and_environment_token(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_TOKEN", "configured-token")

    settings = load_settings(Path("config/gateway.example.yaml"))

    assert settings.gateway_token == "configured-token"
    route = settings.resolve_route("glm51-with-gpt55-advisor")
    assert route.executor.provider == "provider1"
    assert route.executor.model == "glm-5.1"
    assert route.advisor.provider == "provider3"
    assert route.advisor.model == "claude-opus-4-8"
    assert settings.ingress.path == "/v1/messages"
    assert "authorization" in settings.ingress.auth_header_allowlist
    assert settings.observability.redact_secrets is True
    assert settings.advisor.schema_mode == "behavioral"


def test_example_smoke_route_uses_existing_enabled_providers() -> None:
    settings = load_settings(Path("config/gateway.example.yaml"))

    route = settings.resolve_route("glm51-with-gpt55-advisor")
    executor_gate = settings.provider_gate(route.executor.provider)
    advisor_gate = settings.provider_gate(route.advisor.provider)

    assert route.executor.provider in settings.providers
    assert route.advisor.provider in settings.providers
    assert executor_gate.enabled is True
    assert advisor_gate.enabled is True


def test_load_settings_without_path_reads_default_config(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_TOKEN", "default-configured-token")

    settings = load_settings()

    assert settings.gateway_token == "default-configured-token"
    route = settings.resolve_route("glm51-with-gpt55-advisor")
    assert route.executor.provider == "provider1"
    assert route.executor.model == "glm-5.1"
    assert route.advisor.provider == "provider3"
    assert route.advisor.model == "claude-opus-4-8"


def test_create_app_without_explicit_settings_uses_default_routes(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_TOKEN", raising=False)

    app = create_app()

    assert "glm51-with-gpt55-advisor" in app.state.settings.routes
    assert app.state.ledger is not None
    assert app.state.checkpointer is not None


def test_create_app_honors_explicit_memory_ledger_settings() -> None:
    settings = Settings(ledger={"backend": "memory", "max_entries": 2})

    app = create_app(settings=settings)

    assert app.state.ledger.max_entries == 2


def test_settings_preserve_usage_and_budget_metadata_defaults() -> None:
    settings = Settings()

    assert settings.observability.redact_secrets is True
    assert settings.ledger.metadata_identity_fields == ["thread_id"]
    assert settings.ledger.user_identity_fields == ["user_id", "user"]
    assert settings.ledger.max_entries == 1024
