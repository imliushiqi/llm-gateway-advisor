"""Semantic dry-run validation for gateway settings."""

from __future__ import annotations

import os
import re
import socket
from urllib.parse import parse_qsl, urlsplit, urlunsplit

from llm_gateway_advisor.config.presets import get_preset
from llm_gateway_advisor.config.settings import ALIAS_PATTERN, RouteConfig, Settings
from llm_gateway_advisor.observability.logging import REDACTED, redact_value

SUPPORTED_ADAPTERS = frozenset({"anthropic", "openai_compatible"})
HEADER_PATTERN = re.compile(r"^[A-Za-z0-9!#$%&'*+.^_`|~-]+$")
SENSITIVE_QUERY_NAMES = {"api_key", "apikey", "access_token", "token", "secret", "key"}


class ConfigValidationError(ValueError):
    """Raised when dry-run semantic config validation fails."""

    def __init__(self, diagnostics: tuple[str, ...]) -> None:
        super().__init__("\n".join(diagnostics))
        self.diagnostics = diagnostics


def validate_settings(settings: Settings) -> list[str]:
    """Validate config-owned routing without constructing adapters or touching networks."""

    errors: list[str] = []
    diagnostics: list[str] = []

    _validate_header_allowlist(settings, errors)
    _validate_providers(settings, errors)
    _validate_routes(settings, errors)
    _validate_budget(settings, errors)
    _validate_advisor_schema(settings, errors)

    if errors:
        raise ConfigValidationError(tuple(sorted(errors)))

    diagnostics.append(f"validated {len(settings.routes)} route aliases")
    diagnostics.append(f"validated {len(settings.providers)} configured providers")
    if settings.budget.enforcement_enabled:
        diagnostics.append(
            f"budget enforcement enabled with {settings.budget.max_session_tokens} max_session_tokens"
        )
    else:
        diagnostics.append("budget enforcement disabled; provider dispatch remains unchanged")
    diagnostics.append("usage metadata remains provider-reported; budget enforcement is metadata-only")
    diagnostics.append(f"advisor schema mode: {settings.advisor.schema_mode}")
    return diagnostics


def _validate_advisor_schema(settings: Settings, errors: list[str]) -> None:
    if settings.advisor.schema_mode not in {"behavioral", "high_fidelity"}:
        errors.append("advisor.schema_mode must be behavioral or high_fidelity")


def _validate_budget(settings: Settings, errors: list[str]) -> None:
    if settings.budget.enforcement_enabled and (
        settings.budget.max_session_tokens is None or settings.budget.max_session_tokens <= 0
    ):
        errors.append("budget.max_session_tokens must be positive when budget.enforcement_enabled is true")


def _validate_header_allowlist(settings: Settings, errors: list[str]) -> None:
    seen: dict[str, str] = {}
    for header_name in settings.ingress.auth_header_allowlist:
        normalized = header_name.lower()
        if HEADER_PATTERN.fullmatch(header_name) is None:
            errors.append(f"ingress.auth_header_allowlist contains invalid header name '{header_name}'")
        if normalized in seen:
            errors.append(
                "ingress.auth_header_allowlist contains duplicate normalized header "
                f"'{normalized}' from '{seen[normalized]}' and '{header_name}'"
            )
        seen[normalized] = header_name


def _validate_providers(settings: Settings, errors: list[str]) -> None:
    for provider_name, provider_config in settings.providers.items():
        _validate_preset_provider(provider_name, provider_config, errors)
        gate = settings.provider_gate(provider_name)
        if gate.adapter_type not in SUPPORTED_ADAPTERS:
            errors.append(
                f"provider '{provider_name}' uses unsupported adapter '{_safe(gate.adapter_type)}'; "
                f"supported adapters: {', '.join(sorted(SUPPORTED_ADAPTERS))}"
            )
        base_url = provider_config.get("base_url")
        if base_url is not None and (not _valid_base_url(base_url) or _base_url_contains_sensitive_query(base_url)):
            errors.append(f"provider '{provider_name}' has invalid base_url '{_safe_base_url(base_url)}'")


def _validate_preset_provider(provider_name: str, provider_config: dict[str, object], errors: list[str]) -> None:
    preset_id = provider_config.get("preset")
    if preset_id is None:
        return
    if not isinstance(preset_id, str):
        errors.append(f"provider '{provider_name}' has malformed preset reference '{_safe(preset_id)}'")
        return

    try:
        preset = get_preset(preset_id)
    except ValueError:
        errors.append(f"provider '{provider_name}' references unknown preset '{_safe(preset_id)}'")
        return

    if provider_config.get("adapter") not in {None, "openai_compatible"}:
        errors.append(f"provider '{provider_name}' preset '{preset.identifier}' requires adapter 'openai_compatible'")
    for key, expected in (("base_url", preset.base_url), ("api_key_env", preset.api_key_env)):
        value = provider_config.get(key)
        if value is not None and value != expected:
            safe_value = _safe_base_url(value) if key == "base_url" else _safe(value)
            errors.append(
                f"provider '{provider_name}' preset '{preset.identifier}' {key} must match the catalog value; got '{safe_value}'"
            )
    if not _valid_env_name(preset.api_key_env):
        errors.append(f"provider '{provider_name}' preset '{preset.identifier}' has invalid api_key_env")


def _validate_routes(settings: Settings, errors: list[str]) -> None:
    for alias in sorted(settings.routes):
        route = settings.routes[alias]
        if ALIAS_PATTERN.fullmatch(alias) is None:
            errors.append(f"route alias '{alias}' is invalid; use lowercase letters, digits, dots, underscores, and hyphens")
        _validate_route_endpoint(settings, errors, alias, route, "executor")
        _validate_route_endpoint(settings, errors, alias, route, "advisor")


def _validate_route_endpoint(settings: Settings, errors: list[str], alias: str, route: RouteConfig, role_name: str) -> None:
    endpoint = getattr(route, role_name)
    if endpoint.provider not in settings.providers:
        errors.append(f"route '{alias}' {role_name} references unknown provider '{endpoint.provider}'")
        return
    gate = settings.provider_gate(endpoint.provider)
    if gate.enabled is not True:
        errors.append(f"route '{alias}' {role_name} references disabled provider '{endpoint.provider}'")
    if not endpoint.model:
        errors.append(f"route '{alias}' {role_name} must declare a provider model")
        return

    preset_id = settings.providers[endpoint.provider].get("preset")
    if isinstance(preset_id, str):
        try:
            preset = get_preset(preset_id)
            preset.resolve_model(endpoint.model)
        except ValueError:
            errors.append(
                f"route '{alias}' {role_name} model alias '{_safe(endpoint.model)}' is not supported by preset '{_safe(preset_id)}'"
            )


def _valid_env_name(name: str) -> bool:
    return re.fullmatch(r"[A-Z_][A-Z0-9_]*", name) is not None


def _valid_base_url(base_url: object) -> bool:
    if not isinstance(base_url, str):
        return False
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    if parsed.scheme == "http":
        return parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    return True


def _base_url_contains_sensitive_query(base_url: object) -> bool:
    if not isinstance(base_url, str):
        return False
    return any(key.lower() in SENSITIVE_QUERY_NAMES for key, _ in parse_qsl(urlsplit(base_url).query, keep_blank_values=True))


def _safe(value: object) -> str:
    redacted = redact_value(value)
    return redacted if isinstance(redacted, str) else str(redacted)


def _safe_base_url(value: object) -> str:
    if not isinstance(value, str):
        return _safe(value)
    parsed = urlsplit(value)
    if not parsed.query:
        return _safe(value)
    query = "&".join(
        f"{key}={REDACTED if key.lower() in SENSITIVE_QUERY_NAMES else query_value}"
        for key, query_value in parse_qsl(parsed.query, keep_blank_values=True)
    )
    return _safe(urlunsplit((parsed.scheme, parsed.netloc, parsed.path, query, parsed.fragment)))
