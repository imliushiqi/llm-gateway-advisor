"""Gateway-owned advisor schema policy contracts."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from llm_gateway_advisor.adapters.base import AdapterMessageRequest
from llm_gateway_advisor.services.streaming import AdvisorToolBlock


class AdvisorSchemaMode(StrEnum):
    """Operator-selectable advisor schema compatibility modes."""

    BEHAVIORAL = "behavioral"
    HIGH_FIDELITY = "high_fidelity"


_ADVISOR_TOOL_NAME = "advisor"
_ADVISOR_DESCRIPTION = "Consult the advisor model for strategic guidance"
_ADVISOR_SYSTEM_INSTRUCTION = "Give concise strategic advice for the coding agent. Focus on tradeoffs and next actions."
_HIGH_FIDELITY_SCHEMA_VERSION = "advisor-tool-schema/v1"


@dataclass(frozen=True, slots=True)
class AdvisorSchemaPolicy:
    """Immutable authority for the gateway-owned advisor logical contract."""

    mode: AdvisorSchemaMode = AdvisorSchemaMode.BEHAVIORAL

    @property
    def tool_name(self) -> str:
        """Return the stable executor-facing advisor tool name."""

        return _ADVISOR_TOOL_NAME

    @property
    def schema_version(self) -> str | None:
        """Return the internal strict-contract version when applicable."""

        if self.mode is AdvisorSchemaMode.HIGH_FIDELITY:
            return _HIGH_FIDELITY_SCHEMA_VERSION
        return None

    def tool_definition(self) -> dict[str, Any]:
        """Return the mode-specific logical advisor descriptor."""

        if self.mode is AdvisorSchemaMode.BEHAVIORAL:
            return {
                "type": "custom",
                "name": _ADVISOR_TOOL_NAME,
                "description": _ADVISOR_DESCRIPTION,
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
        return {
            "type": "custom",
            "name": _ADVISOR_TOOL_NAME,
            "description": _ADVISOR_DESCRIPTION,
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

    def validate_input(self, value: object) -> dict[str, Any]:
        """Validate and normalize an advisor invocation before subrequest construction."""

        if self.mode is AdvisorSchemaMode.BEHAVIORAL:
            return dict(value) if isinstance(value, Mapping) else {"question": value}
        if not isinstance(value, Mapping):
            raise ValueError("high_fidelity advisor input must be an object")
        if set(value) != {"question"}:
            raise ValueError("high_fidelity advisor input must contain only question")
        question = value["question"]
        if not isinstance(question, str) or not question.strip():
            raise ValueError("high_fidelity advisor question must be a non-empty string")
        return {"question": question}

    def build_advisor_request(
        self,
        invocation: AdvisorToolBlock,
        *,
        request_id: str,
        client_model_alias: str,
        provider_model: str,
        max_tokens: int | None,
        forwarded_headers: Mapping[str, str],
    ) -> AdapterMessageRequest:
        """Build the existing non-streaming advisor request from a validated invocation."""

        input_value = invocation.complete_input
        validated_input = self.validate_input(input_value)
        question = validated_input.get("question")
        content = str(question or input_value)
        return AdapterMessageRequest(
            request_id=request_id,
            client_model_alias=client_model_alias,
            provider_model=provider_model,
            messages=[{"role": "user", "content": content}],
            system=_ADVISOR_SYSTEM_INSTRUCTION,
            max_tokens=max_tokens,
            stream=False,
            forwarded_headers=forwarded_headers,
        )
