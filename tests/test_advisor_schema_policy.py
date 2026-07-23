from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from llm_gateway_advisor.services.advisor_schema import AdvisorSchemaMode, AdvisorSchemaPolicy
from llm_gateway_advisor.services.streaming import AdvisorToolBlock


LEGACY_DESCRIPTOR = {
    "type": "custom",
    "name": "advisor",
    "description": "Consult the advisor model for strategic guidance",
    "input_schema": {
        "type": "object",
        "properties": {
            "question": {
                "type": "string",
                "description": "The question or decision point to consult about",
            }
        },
        "required": ["question"],
    },
}


def _invocation(value: str) -> AdvisorToolBlock:
    return AdvisorToolBlock(tool_use_id="toolu_policy", tool_name="advisor", block_index=0, partial_json=value)


def test_behavioral_policy_reproduces_legacy_descriptor_and_is_immutable() -> None:
    policy = AdvisorSchemaPolicy()

    assert policy.mode is AdvisorSchemaMode.BEHAVIORAL
    assert policy.tool_definition() == LEGACY_DESCRIPTOR
    assert policy.tool_name == "advisor"
    assert policy.validate_input({"question": "What should we do?"}) == {"question": "What should we do?"}
    with pytest.raises(FrozenInstanceError):
        policy.mode = AdvisorSchemaMode.HIGH_FIDELITY  # type: ignore[misc]


def test_high_fidelity_policy_emits_only_gateway_owned_closed_generic_tool_subset() -> None:
    policy = AdvisorSchemaPolicy(AdvisorSchemaMode.HIGH_FIDELITY)

    descriptor = policy.tool_definition()

    assert policy.schema_version == "advisor-tool-schema/v1"
    assert descriptor == {
        "type": "custom",
        "name": "advisor",
        "description": "Consult the advisor model for strategic guidance",
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "question": {
                    "type": "string",
                    "minLength": 1,
                    "description": "The question or decision point to consult about",
                }
            },
            "required": ["question"],
        },
    }
    assert "strict" not in descriptor
    assert "schema_version" not in descriptor
    assert "official Claude Code" not in str(descriptor)


@pytest.mark.parametrize(
    "value",
    [None, [], "question", {}, {"question": ""}, {"question": "   "}, {"question": 1}, {"question": "valid", "extra": True}],
)
def test_high_fidelity_rejects_invalid_input_before_building_request(value: object) -> None:
    policy = AdvisorSchemaPolicy(AdvisorSchemaMode.HIGH_FIDELITY)

    with pytest.raises(ValueError):
        policy.build_advisor_request(
            _invocation(__import__("json").dumps(value)),
            request_id="req_policy",
            client_model_alias="route",
            provider_model="advisor-model",
            max_tokens=64,
            forwarded_headers={"authorization": "Bearer test"},
        )


def test_high_fidelity_valid_input_builds_existing_non_streaming_advisor_request() -> None:
    policy = AdvisorSchemaPolicy(AdvisorSchemaMode.HIGH_FIDELITY)

    request = policy.build_advisor_request(
        _invocation('{"question":"What is the safest rollout?"}'),
        request_id="req_policy",
        client_model_alias="route",
        provider_model="advisor-model",
        max_tokens=64,
        forwarded_headers={"authorization": "Bearer test"},
    )

    assert request.request_id == "req_policy"
    assert request.client_model_alias == "route"
    assert request.provider_model == "advisor-model"
    assert request.messages == [{"role": "user", "content": "What is the safest rollout?"}]
    assert request.system == "Give concise strategic advice for the coding agent. Focus on tradeoffs and next actions."
    assert request.max_tokens == 64
    assert request.stream is False
    assert request.forwarded_headers == {"authorization": "Bearer test"}
