from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.fake import FakeProviderAdapter
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import ProviderEndpoint, RouteConfig, Settings


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "messages"
STREAMING_FIXTURE_DIR = Path(__file__).parent / "fixtures" / "streaming"
MODEL_ALIAS = "glm51-with-gpt55-advisor"


@pytest.fixture
def message_fixture_dir() -> Path:
    return FIXTURE_DIR


@pytest.fixture
def success_fixture(message_fixture_dir: Path) -> dict:
    return json.loads((message_fixture_dir / "success.basic.json").read_text())


@pytest.fixture
def provider_error_fixture(message_fixture_dir: Path) -> dict:
    return json.loads((message_fixture_dir / "error.provider-unavailable.json").read_text())


@pytest.fixture
def settings() -> Settings:
    return Settings(
        routes={
            MODEL_ALIAS: RouteConfig(
                executor=ProviderEndpoint(provider="fake", model="fake-executor-model"),
                advisor=ProviderEndpoint(provider="fake", model="fake-advisor-model"),
            )
        },
        providers={"fake": {"api_key": "sk-test-secret"}},
        gateway_token=None,
    )


@pytest.fixture
def authed_settings(settings: Settings) -> Settings:
    data = settings.model_dump()
    data["LLM_GATEWAY_TOKEN"] = "secret-token"
    return Settings(**data)


@pytest.fixture
def fake_adapter(message_fixture_dir: Path) -> FakeProviderAdapter:
    return FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")


@pytest.fixture
def provider_error_adapter(message_fixture_dir: Path) -> FakeProviderAdapter:
    return FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="provider_error_normalized")


@pytest.fixture
def client(settings: Settings, fake_adapter: FakeProviderAdapter) -> TestClient:
    app = create_app(settings=settings, adapters={"fake": fake_adapter})
    return TestClient(app)


@pytest.fixture
def authed_client(authed_settings: Settings, fake_adapter: FakeProviderAdapter) -> TestClient:
    app = create_app(settings=authed_settings, adapters={"fake": fake_adapter})
    return TestClient(app)


@pytest.fixture
def provider_error_client(settings: Settings, provider_error_adapter: FakeProviderAdapter) -> TestClient:
    app = create_app(settings=settings, adapters={"fake": provider_error_adapter})
    return TestClient(app)


@pytest.fixture
def streaming_fixture_dir() -> Path:
    return STREAMING_FIXTURE_DIR


@pytest.fixture
def streaming_text_adapter(streaming_fixture_dir: Path) -> FakeProviderAdapter:
    return FakeProviderAdapter(fixture_dir=streaming_fixture_dir, fixture_id="stream_text_minimal")


@pytest.fixture
def streaming_hold_adapter(streaming_fixture_dir: Path) -> FakeProviderAdapter:
    return FakeProviderAdapter(fixture_dir=streaming_fixture_dir, fixture_id="stream_tool_use_advisor_hold")


@pytest.fixture
def streaming_failure_adapter(streaming_fixture_dir: Path) -> FakeProviderAdapter:
    return FakeProviderAdapter(fixture_dir=streaming_fixture_dir, fixture_id="stream_advisor_failure")
