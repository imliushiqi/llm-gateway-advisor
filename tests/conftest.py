from __future__ import annotations

import asyncio
import inspect
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.fake import FakeProviderAdapter
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import ProviderEndpoint, RouteConfig, Settings


def _load_fixture(fixture_dir: Path, fixture_id: str) -> dict:
    for path in sorted(fixture_dir.glob("*.json")):
        data = json.loads(path.read_text())
        if data.get("fixture_id") == fixture_id:
            return data
    raise AssertionError(f"fixture_id not found: {fixture_id}")


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "messages"
STREAMING_FIXTURE_DIR = Path(__file__).parent / "fixtures" / "streaming"
MODEL_ALIAS = "glm51-with-gpt55-advisor"


def pytest_pyfunc_call(pyfuncitem: pytest.Function) -> bool | None:
    """Run pytest.mark.asyncio tests without an external pytest plugin."""

    if pyfuncitem.get_closest_marker("asyncio") is None:
        return None
    test_function = pyfuncitem.obj
    if not inspect.iscoroutinefunction(test_function):
        return None
    funcargs = {
        arg: pyfuncitem.funcargs[arg]
        for arg in pyfuncitem._fixtureinfo.argnames
        if arg in pyfuncitem.funcargs
    }
    asyncio.run(test_function(**funcargs))
    return True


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
def settings(request: pytest.FixtureRequest) -> Settings:
    schema_mode = getattr(request, "param", "behavioral")
    return Settings(
        routes={
            MODEL_ALIAS: RouteConfig(
                executor=ProviderEndpoint(provider="fake", model="fake-executor-model"),
                advisor=ProviderEndpoint(provider="fake", model="fake-advisor-model"),
            )
        },
        providers={"fake": {"api_key": "sk-test-secret"}},
        gateway_token=None,
        advisor={"schema_mode": schema_mode},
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


@pytest.fixture
def streaming_client_factory(settings: Settings, streaming_fixture_dir: Path, message_fixture_dir: Path):
    def build(executor_fixture_id: str, advisor_fixture_id: str = "non_stream_text_minimal") -> TestClient:
        executor = FakeProviderAdapter(
            fixture_dir=streaming_fixture_dir,
            fixture_id=executor_fixture_id,
            provider_name="fake-executor",
        )
        advisor = FakeProviderAdapter(
            fixture_dir=message_fixture_dir,
            fixture_id=advisor_fixture_id,
            provider_name="fake-advisor",
        )
        app = create_app(settings=settings, adapters={"fake": executor, "fake-advisor": advisor})
        route = settings.routes[MODEL_ALIAS]
        route.advisor.provider = "fake-advisor"
        return TestClient(app)

    return build


@pytest.fixture
def streaming_text_fixture(streaming_fixture_dir: Path) -> dict:
    return _load_fixture(streaming_fixture_dir, "stream_text_minimal")


@pytest.fixture
def streaming_hold_fixture(streaming_fixture_dir: Path) -> dict:
    return _load_fixture(streaming_fixture_dir, "stream_tool_use_advisor_hold")


@pytest.fixture
def streaming_failure_fixture(streaming_fixture_dir: Path) -> dict:
    return _load_fixture(streaming_fixture_dir, "stream_advisor_failure")
