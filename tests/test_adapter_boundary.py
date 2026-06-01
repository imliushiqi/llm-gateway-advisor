from pathlib import Path
from typing import get_type_hints

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest, ProviderAdapter


def test_provider_adapter_protocol_exposes_required_methods():
    for method_name in [
        "capabilities",
        "complete",
        "stream",
        "extract_usage",
        "normalize_error",
    ]:
        assert hasattr(ProviderAdapter, method_name)


def test_adapter_message_request_preserves_alias_and_provider_model_boundary():
    hints = get_type_hints(AdapterMessageRequest)

    for field in [
        "request_id",
        "client_model_alias",
        "provider_model",
        "messages",
        "max_tokens",
        "stream",
    ]:
        assert field in hints


def test_adapter_error_contains_sanitized_error_fields():
    error = AdapterError(
        kind="provider_unavailable",
        status_code=503,
        retryable=True,
        message="Provider is temporarily unavailable.",
        provider_code="upstream_overloaded",
        raw_error_ref="redacted:abc",
    )

    assert error.kind == "provider_unavailable"
    assert error.status_code == 503
    assert error.retryable is True
    assert error.message == "Provider is temporarily unavailable."
    assert error.provider_code == "upstream_overloaded"
    assert error.raw_error_ref == "redacted:abc"


def test_adapter_boundary_has_no_concrete_provider_imports():
    text = Path("src/llm_gateway_advisor/adapters/base.py").read_text()
    imports = [line for line in text.splitlines() if line.startswith("import ") or line.startswith("from ")]
    assert not any(
        any(pkg in line.lower() for pkg in ["anthropic", "openai", "litellm"])
        for line in imports
    )
