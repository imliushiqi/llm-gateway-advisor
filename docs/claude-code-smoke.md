# Claude Code Smoke Acceptance

This guide is the Phase 4 operator smoke path for the local Anthropic Messages-compatible gateway. It keeps the acceptance surface narrow: validate one static config, start the local gateway, point Claude Code at the local `/v1/messages` endpoint after endpoint syntax is verified, run one non-stream request, run one streaming/advisor request, and run one expected safe failure check.

## Prerequisites

- `uv`
- `curl`
- `jq`
- Claude Code CLI
- Optional provider credentials for live local use, such as `ANTHROPIC_API_KEY`, matching `config/gateway.example.yaml`

Do not paste provider secrets into shell history, issue reports, or logs. The examples below use static route aliases from `config/gateway.example.yaml`; they do not use request-time provider, model, or base URL overrides.

## 1. Prepare and validate config

Copy or edit the example config only if your local provider names, base URLs, or model aliases differ:

```bash
cp config/gateway.example.yaml config/gateway.local.yaml
```

Validate the config before starting the gateway:

```bash
uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml
```

Expected pass signal: the command exits `0` and prints a validation success message. If it fails, fix the static config rather than adding request-time provider override fields.

## 2. Start the local gateway

Start FastAPI with the existing app import path:

```bash
uv run uvicorn llm_gateway_advisor.app:create_app --factory --host 127.0.0.1 --port 8000
```

Expected pass signal: Uvicorn reports that it is serving on `http://127.0.0.1:8000`.

## 3. Claude Code endpoint syntax checkpoint

Blocking verification required before this section is final acceptance evidence.

The gateway endpoint Claude Code must target is:

```text
http://127.0.0.1:8000/v1/messages
```

This draft intentionally does not claim the exact Claude Code custom endpoint setting name, environment variable, CLI flag, or settings JSON shape. Verify the current official Claude Code documentation or trusted local Claude Code settings behavior, then replace this checkpoint with the verified configuration mechanism.

Checkpoint pass signal: a human/doc verification confirms the exact Claude Code custom Anthropic-compatible endpoint syntax, or supplies corrected syntax plus a source reference.

## 4. Non-stream `/v1/messages` smoke

Run a deterministic non-streaming request through the gateway route alias:

```bash
curl -sS http://127.0.0.1:8000/v1/messages \
  -H 'content-type: application/json' \
  -d '{
    "model": "glm51-with-gpt55-advisor",
    "stream": false,
    "max_tokens": 128,
    "messages": [
      {
        "role": "user",
        "content": [
          {"type": "text", "text": "Explain the project goal in one sentence."}
        ]
      }
    ]
  }' | jq .
```

Expected pass signals:

- HTTP status is `200`.
- Response `type` is `message` and `role` is `assistant`.
- Response `model` remains the opaque route alias `glm51-with-gpt55-advisor`.
- Response includes a text content block.
- Response includes non-negative `usage.input_tokens` and `usage.output_tokens` when the provider reports usage.

Automated contract anchor:

```bash
uv run --extra dev pytest tests/test_messages_contract.py -q
```

## 5. Streaming/advisor `/v1/messages` smoke

Run one streaming request that asks the executor to consult advisor before finalizing:

```bash
curl -N http://127.0.0.1:8000/v1/messages \
  -H 'content-type: application/json' \
  -d '{
    "model": "glm51-with-gpt55-advisor",
    "stream": true,
    "max_tokens": 256,
    "messages": [
      {
        "role": "user",
        "content": [
          {"type": "text", "text": "Draft the implementation plan and ask advisor before finalizing."}
        ]
      }
    ]
  }'
```

Expected pass signals:

- Response content type is `text/event-stream`.
- Public SSE events preserve Anthropic-style ordering: `message_start`, content block events, `message_delta`, then `message_stop`.
- If the executor emits an advisor tool use, the gateway holds internally, injects a `tool_result`, then resumes executor text.
- Internal orchestration markers such as `advisor_hold`, `advisor_result_injected`, and `executor_resume` are not emitted to the client.
- Usage metadata appears in stream message delta when the provider reports it.

Automated contract anchor:

```bash
uv run --extra dev pytest tests/test_streaming_contract.py tests/test_usage_aggregation.py -q
```

## 6. Safe failure smoke

Run one expected failure request that proves gateway-owned validation and sanitized error behavior. This request uses an unsupported request-time provider override field and must be rejected before any provider call:

```bash
curl -sS -o /tmp/llm-gateway-safe-failure.json -w '%{http_code}\n' \
  http://127.0.0.1:8000/v1/messages \
  -H 'content-type: application/json' \
  -d '{
    "model": "glm51-with-gpt55-advisor",
    "stream": false,
    "max_tokens": 64,
    "provider": "not-allowed",
    "messages": [
      {
        "role": "user",
        "content": [
          {"type": "text", "text": "This should fail safely."}
        ]
      }
    ]
  }'
cat /tmp/llm-gateway-safe-failure.json | jq .
```

Expected pass signals:

- HTTP status is `400` or another gateway-owned rejection status, not a provider raw error.
- Body shape is a gateway error envelope with `type: "error"` and an `error.type` value.
- Response does not include provider secrets, bearer tokens, API keys, raw request bodies, or provider stack traces.
- The operator can keep the JSON response as acceptance evidence without redacting secrets manually.

Automated redaction/error anchors:

```bash
uv run --extra dev pytest tests/test_auth_and_errors.py tests/test_logging_redaction.py -q
```

## 7. Phase 4 contract verification bundle

Before recording smoke acceptance, run the fixture-backed contract checks used by this guide:

```bash
uv run --extra dev pytest tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_usage_aggregation.py -q
```

Expected pass signal: all selected tests pass. These tests anchor the non-streaming response shape, streaming/advisor event ordering, absence of internal stream markers, safe advisor failure injection, and usage metadata aggregation expectations.
