"""Typed configuration for gateway-owned provider routing."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from llm_gateway_advisor.config.resources import packaged_template_text, resolve_config_path

ALIAS_PATTERN = re.compile(r"^[a-z0-9._-]+$")


class IngressConfig(BaseModel):
    """Ingress configuration shared by later HTTP handlers."""

    path: str = "/v1/messages"
    auth_header_allowlist: list[str] = Field(
        default_factory=lambda: ["authorization", "anthropic-version", "anthropic-beta"]
    )
    stream_timeout_seconds: float = Field(default=300.0, gt=0)


class ProviderEndpoint(BaseModel):
    """Configured provider/model endpoint resolved from an opaque alias."""

    provider: str
    model: str


class RouteConfig(BaseModel):
    """Executor/advisor provider-model pair for a client-visible alias."""

    executor: ProviderEndpoint
    advisor: ProviderEndpoint


class AdapterGateConfig(BaseModel):
    """Provider adapter construction gate resolved from server-side config."""

    enabled: bool = False
    adapter_type: str


class ObservabilityConfig(BaseModel):
    """Observability defaults that avoid secret disclosure."""

    redact_secrets: bool = True


class LedgerConfig(BaseModel):
    """Configured session storage backend and request identity settings."""

    backend: Literal["sqlite", "memory"] = "sqlite"
    database_path: Path = Field(default_factory=lambda: Path.home() / ".local" / "share" / "llm-gateway-advisor" / "ledger.db")
    @field_validator("database_path", mode="before")
    @classmethod
    def expand_database_path(cls, value: str | Path) -> Path:
        return Path(value).expanduser()

    metadata_identity_fields: list[str] = Field(default_factory=lambda: ["thread_id"])
    user_identity_fields: list[str] = Field(default_factory=lambda: ["user_id", "user"])
    max_entries: int = Field(default=1024, gt=0)


class BudgetConfig(BaseModel):
    """Session-level token allowance for optional hard budget enforcement."""

    enforcement_enabled: bool = False
    max_session_tokens: int | None = Field(default=None, gt=0, le=1_000_000_000)

    @model_validator(mode="after")
    def require_allowance_when_enabled(self) -> "BudgetConfig":
        if self.enforcement_enabled and self.max_session_tokens is None:
            raise ValueError("max_session_tokens must be positive when enforcement is enabled")
        return self


class AdvisorConfig(BaseModel):
    """Operator-selected schema compatibility contract for advisor tool injection."""

    schema_mode: Literal["behavioral", "high_fidelity"] = "behavioral"


class Settings(BaseSettings):
    """Gateway settings with config-owned routing and optional local auth."""

    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    ingress: IngressConfig = Field(default_factory=IngressConfig)
    routes: dict[str, RouteConfig] = Field(default_factory=dict)
    providers: dict[str, dict[str, Any]] = Field(default_factory=dict)
    observability: ObservabilityConfig = Field(default_factory=ObservabilityConfig)
    ledger: LedgerConfig = Field(default_factory=LedgerConfig)
    budget: BudgetConfig = Field(default_factory=BudgetConfig)
    advisor: AdvisorConfig = Field(default_factory=AdvisorConfig)
    gateway_token: str | None = Field(default=None, validation_alias="LLM_GATEWAY_TOKEN")

    @model_validator(mode="after")
    def validate_route_aliases(self) -> "Settings":
        for alias in self.routes:
            if not ALIAS_PATTERN.fullmatch(alias):
                raise ValueError(
                    "route aliases must match ^[a-z0-9._-]+$ and cannot contain @ or #"
                )
        return self

    def provider_gate(self, provider_name: str) -> AdapterGateConfig:
        """Return the fail-closed construction gate for a configured provider."""

        config = self.providers.get(provider_name, {})
        adapter_type = config.get("adapter", provider_name)
        return AdapterGateConfig(
            enabled=config.get("enabled") is True,
            adapter_type=adapter_type if isinstance(adapter_type, str) else provider_name,
        )

    def resolved_provider_config(self, provider_name: str) -> dict[str, Any]:
        """Return a provider configuration derived from a selected static preset."""

        config = dict(self.providers.get(provider_name, {}))
        preset_id = config.get("preset")
        if not isinstance(preset_id, str):
            return config

        from llm_gateway_advisor.config.presets import get_preset

        preset = get_preset(preset_id)
        config.update(
            base_url=preset.base_url,
            api_key_env=preset.api_key_env,
            supports_streaming_messages=preset.capabilities.text_streaming,
            supports_tool_use_blocks=preset.capabilities.tool_streaming,
            supports_usage_metadata=preset.capabilities.streaming_usage,
            supports_streaming_tool_use=preset.capabilities.tool_streaming,
            supports_streaming_usage=preset.capabilities.streaming_usage,
        )
        return config

    def resolve_route(self, client_model_alias: str) -> RouteConfig:
        """Resolve an opaque client model alias to configured provider internals."""

        if client_model_alias not in self.routes:
            raise KeyError(f"unknown route alias: {client_model_alias}")
        route = self.routes[client_model_alias]
        return RouteConfig(
            executor=self._resolve_endpoint(route.executor),
            advisor=self._resolve_endpoint(route.advisor),
        )

    def _resolve_endpoint(self, endpoint: ProviderEndpoint) -> ProviderEndpoint:
        config = self.providers.get(endpoint.provider, {})
        preset_id = config.get("preset")
        if not isinstance(preset_id, str):
            return endpoint

        from llm_gateway_advisor.config.presets import get_preset

        return ProviderEndpoint(provider=endpoint.provider, model=get_preset(preset_id).resolve_model(endpoint.model))


def _load_yaml_mapping_text(text: str, source: str) -> dict[str, Any]:
    """Parse the limited YAML shape used by gateway configuration."""

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - exercised only without PyYAML
        raise RuntimeError("YAML config loading requires PyYAML in the execution environment") from exc

    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ValueError(f"settings file contains invalid YAML: {source}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"settings file must contain a mapping: {source}")
    return data


def _load_yaml_mapping(path: Path) -> dict[str, Any]:
    """Load the limited YAML shape used by a selected filesystem config."""

    return _load_yaml_mapping_text(path.read_text(encoding="utf-8"), str(path))


def load_settings(
    path: str | Path | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    cwd: Path | None = None,
) -> Settings:
    """Load deterministic YAML settings plus LLM_GATEWAY_TOKEN from the environment."""

    runtime_environ = os.environ if environ is None else environ
    selected_path = resolve_config_path(
        Path(path) if path is not None else None,
        environ=runtime_environ,
        cwd=Path.cwd() if cwd is None else cwd,
    )
    data = (
        _load_yaml_mapping(selected_path)
        if selected_path is not None
        else _load_yaml_mapping_text(packaged_template_text(), "packaged gateway template")
    )
    token = runtime_environ.get("LLM_GATEWAY_TOKEN")
    if token:
        data["gateway_token"] = token
    return Settings(**data)
