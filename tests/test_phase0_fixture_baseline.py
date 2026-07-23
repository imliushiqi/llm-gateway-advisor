"""Phase-0 golden fixture baseline consistency.

Enforces that the checked-in JSON fixtures under ``tests/fixtures/`` remain
semantically consistent with the Phase-0 golden YAML baseline in
``.planning/milestones/v1.0-phases/phase-0/fixtures/``. The Phase-0 YAML is the authoritative
golden baseline; the JSON fixtures are consumed at runtime by the fake provider
and contract tests. This guards against silent drift between the two layers
(audit BLOCKER affecting R1/R3/R9/R22 traceability).

Golden source: the per-fixture YAML files (not the manifest, which is only an
index). The manifest is cross-checked separately against the per-fixture YAML.

Field handling rules (applied throughout this module):

- ``covered_requirements``: checked as a *subset* (YAML ⊆ JSON). The JSON must
  cover at least the Phase-0 baseline requirements. Later phases may
  legitimately *add* coverage (e.g. R5/R7/R8 were added to the advisor-hold
  fixture in Phase 2), but baseline requirements must never be silently dropped.

- ``transcript_assertions``: present in the Phase-0 streaming YAML but has no
  runtime consumer in the JSON fixtures or tests today. It is carried into the
  JSON for baseline fidelity only; this module asserts presence/equality, not
  consumption.

- ``model`` alias: EXEMPT. The YAML draft uses ``executor-default`` while the
  JSON/implementation uses concrete route aliases (e.g.
  ``glm51-with-gpt55-advisor``). The two naming systems differ by design.

- ``provider`` name: EXEMPT for the same naming-system reason (YAML draft
  ``fake-provider`` vs implemented adapter key ``fake``).

- ``stop_reason`` shape: EXEMPT from exact shape. The YAML draft uses a
  ``{normalized, raw}`` object; the implemented Anthropic-compatible contract
  collapses ``end_turn`` to a plain string while keeping the object form when
  ``normalized != raw``. The normalized value is compared instead.

- ``expected_output`` / runtime fields: JSON is allowed to carry additional
  Anthropic-contract fields (``id``, ``type``, ``stop_sequence``,
  ``provider_behavior``) absent from the YAML draft.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
YAML_DIR = REPO_ROOT / ".planning" / "milestones" / "v1.0-phases" / "phase-0" / "fixtures"
JSON_FIXTURES = REPO_ROOT / "tests" / "fixtures"

# Phase-0 fixture_file (YAML) -> JSON fixture path relative to tests/fixtures.
FIXTURE_MAP: dict[str, tuple[str, str]] = {
    "non-stream-basic.yaml": ("messages", "success.basic.json"),
    "stream-text-minimal.yaml": ("streaming", "stream-text-minimal.json"),
    "stream-hold-resume.yaml": ("streaming", "stream-tool-use-advisor-hold.json"),
    "provider-error-normalized.yaml": ("messages", "error.provider-unavailable.json"),
    "unknown-stop-reason-preserved.yaml": ("messages", "edge.unknown-stop-reason.json"),
}

# Keys whose values use a different naming system in the YAML draft vs the
# implemented JSON contract; exempted from strict alignment.
NAMING_SYSTEM_KEYS: frozenset[str] = frozenset({"model", "name"})


# ---------------------------------------------------------------------------
# YAML loading helpers
# ---------------------------------------------------------------------------

_PLAIN_SCALAR_LINE = re.compile(r"^(?P<indent>\s*[A-Za-z_][\w-]*: )(?P<value>.+)$")


def _sanitize_draft_yaml(text: str) -> str:
    """Quote plain scalar values containing ``: `` so PyYAML can parse them.

    Phase-0 draft YAML fixtures are hand-authored and at least one contains an
    unquoted prose value with an internal ``: `` (a colon followed by a space),
    which PyYAML rejects as a mapping-value error. YAML plain scalars never
    legitimately contain ``: ``, so quoting only the offending values is a safe
    no-op for already-valid files. This sanitizer operates in-memory only; it
    never modifies the source ``.planning/`` files.
    """

    fixed: list[str] = []
    for line in text.splitlines():
        match = _PLAIN_SCALAR_LINE.match(line)
        if (
            match
            and ": " in match.group("value")
            and match.group("value")[0] not in "\"'[]{}|>-*&"
        ):
            escaped = match.group("value").replace('"', '\\"')
            fixed.append(f'{match.group("indent")}"{escaped}"')
        else:
            fixed.append(line)
    return "\n".join(fixed)


def _load_yaml(fixture_file: str) -> dict[str, Any]:
    return yaml.safe_load(_sanitize_draft_yaml((YAML_DIR / fixture_file).read_text()))


def _load_json(fixture_file: str) -> dict[str, Any]:
    sub, name = FIXTURE_MAP[fixture_file]
    return json.loads((JSON_FIXTURES / sub / name).read_text())


def _load_manifest() -> dict[str, dict[str, Any]]:
    manifest = yaml.safe_load((YAML_DIR / "manifest.yaml").read_text())
    return {entry["fixture_file"]: entry for entry in manifest["fixtures"]}


def _normalize_stop_reason(value: Any) -> Any:
    """Collapse ``{normalized, raw}`` objects and plain strings to normalized."""

    if isinstance(value, dict):
        return value.get("normalized")
    return value


# ---------------------------------------------------------------------------
# Manifest <-> per-fixture YAML cross-check (guards the index itself)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fixture_file", list(FIXTURE_MAP))
def test_manifest_covered_requirements_match_per_fixture_yaml(fixture_file: str) -> None:
    manifest = _load_manifest()
    yaml_data = _load_yaml(fixture_file)

    assert set(manifest[fixture_file]["covered_requirements"]) == set(
        yaml_data["covered_requirements"]
    )


# ---------------------------------------------------------------------------
# scenario
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fixture_file", list(FIXTURE_MAP))
def test_scenario_matches_baseline(fixture_file: str) -> None:
    yaml_data = _load_yaml(fixture_file)
    json_data = _load_json(fixture_file)

    assert json_data["scenario"] == yaml_data["scenario"]


# ---------------------------------------------------------------------------
# covered_requirements (baseline floor; later-phase enrichments allowed)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fixture_file", list(FIXTURE_MAP))
def test_covered_requirements_baseline_floor(fixture_file: str) -> None:
    yaml_data = _load_yaml(fixture_file)
    json_data = _load_json(fixture_file)

    baseline = set(yaml_data["covered_requirements"])
    actual = set(json_data["covered_requirements"])

    # JSON must cover at least the Phase-0 baseline (YAML ⊆ JSON). Extras added
    # by later phases are permitted; dropped baseline requirements are drift.
    missing = baseline - actual
    assert not missing, (
        f"{fixture_file}: JSON dropped baseline requirements {sorted(missing)} "
        f"present in the Phase-0 YAML golden baseline"
    )


# ---------------------------------------------------------------------------
# streaming: expected_stream event sequence + payload
# ---------------------------------------------------------------------------

STREAMING_FIXTURES = [
    f for f in FIXTURE_MAP if _load_yaml(f).get("stream") is True
]


@pytest.mark.parametrize("fixture_file", STREAMING_FIXTURES)
def test_expected_stream_event_sequence_matches_baseline(fixture_file: str) -> None:
    yaml_data = _load_yaml(fixture_file)
    json_data = _load_json(fixture_file)

    yaml_stream = yaml_data["expected_stream"]
    json_stream = json_data["expected_stream"]

    assert [event["event"] for event in json_stream] == [
        event["event"] for event in yaml_stream
    ], f"{fixture_file}: expected_stream event type sequence drifted from baseline"
    assert len(json_stream) == len(yaml_stream)

    for index, (yaml_event, json_event) in enumerate(zip(yaml_stream, json_stream)):
        assert json_event["data"] == yaml_event["data"], (
            f"{fixture_file}: expected_stream event #{index} "
            f"({yaml_event['event']}) payload drifted from baseline"
        )


@pytest.mark.parametrize("fixture_file", STREAMING_FIXTURES)
def test_stream_ordering_assertions_match_baseline(fixture_file: str) -> None:
    yaml_data = _load_yaml(fixture_file)
    json_data = _load_json(fixture_file)

    assert json_data["ordering_assertions"] == yaml_data["ordering_assertions"]


@pytest.mark.parametrize("fixture_file", STREAMING_FIXTURES)
def test_stream_transcript_assertions_carried_to_json(fixture_file: str) -> None:
    """transcript_assertions has no runtime consumer; carried for fidelity only."""

    yaml_data = _load_yaml(fixture_file)

    if "transcript_assertions" not in yaml_data:
        pytest.skip("no transcript_assertions in this baseline fixture")

    json_data = _load_json(fixture_file)
    assert json_data["transcript_assertions"] == yaml_data["transcript_assertions"]


# ---------------------------------------------------------------------------
# non-streaming: expected_output semantic fields
# ---------------------------------------------------------------------------

NON_STREAMING_FIXTURES = [
    f for f in FIXTURE_MAP if _load_yaml(f).get("stream") is False
]


def _assert_expected_output_semantic_fields(
    yaml_body: dict[str, Any], json_body: dict[str, Any], label: str
) -> None:
    """Deep-align expected_output body on shared semantic fields.

    JSON is permitted extra Anthropic-contract fields. Naming-system keys
    (model, provider name) are exempt; stop_reason is compared by normalized
    value (see module docstring).
    """

    if "error" in yaml_body:
        yaml_error = yaml_body["error"]
        json_error = json_body["error"]
        assert json_error["type"] == yaml_error["type"], f"{label}: error.type"
        assert json_error["message"] == yaml_error["message"], f"{label}: error.message"
        yaml_provider = yaml_error["provider"]
        json_provider = json_error["provider"]
        # provider "name" is a naming-system field (draft "fake-provider" vs
        # implemented key "fake"); exempt it, align the semantic metadata.
        assert json_provider["retryable"] == yaml_provider["retryable"], f"{label}: provider.retryable"
        assert json_provider["raw_code"] == yaml_provider["raw_code"], f"{label}: provider.raw_code"
        return

    assert json_body["role"] == yaml_body["role"], f"{label}: role"
    assert json_body["content"] == yaml_body["content"], f"{label}: content"
    assert json_body["usage"] == yaml_body["usage"], f"{label}: usage"
    assert _normalize_stop_reason(json_body["stop_reason"]) == _normalize_stop_reason(
        yaml_body["stop_reason"]
    ), f"{label}: stop_reason normalized value"


@pytest.mark.parametrize("fixture_file", NON_STREAMING_FIXTURES)
def test_non_stream_expected_output_semantic_fields(fixture_file: str) -> None:
    yaml_data = _load_yaml(fixture_file)
    json_data = _load_json(fixture_file)

    yaml_output = yaml_data["expected_output"]
    json_output = json_data["expected_output"]

    assert json_output["status"] == yaml_output["status"]
    _assert_expected_output_semantic_fields(
        yaml_output["body"], json_output["body"], fixture_file
    )
