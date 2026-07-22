# Claude Code Smoke Acceptance

This guide is the Phase 4 operator smoke path for the local Anthropic Messages-compatible gateway. It keeps the acceptance surface narrow: validate one static config, start the local gateway, point Claude Code at the local gateway root address, run one non-stream request, run one streaming/advisor request, and run one expected safe failure check.

## Prerequisites

- `uv`
- `curl`
- `jq`
- Claude Code CLI
- Optional provider credentials for live local use, such as `ANTHROPIC_API_KEY`, matching `config/gateway.example.yaml`

Do not paste provider secrets into shell history, issue reports, or logs. The examples below use static route aliases from `config/gateway.example.yaml`; they do not use request-time provider, model, or base URL overrides.

## Offline mode (no API key required)

The steps below run the gateway against the real provider routes, which need a live `ANTHROPIC_API_KEY`. To run the same smoke path with no network and no API key, start the offline launcher instead of performing steps 1 and 2:

```bash
uv run python scripts/smoke_offline.py
```

This serves the same `/v1/messages` ingress on `http://127.0.0.1:8000` by injecting the checked-in `FakeProviderAdapter` under the example config's provider names. Every curl command in steps 4, 5, and 6 then runs verbatim and returns the checked-in fixture responses.

Why a pure-YAML config cannot do this: the config validator (`config/validate.py`) only accepts the real adapter types `anthropic` and `openai_compatible`. That restriction is intentional — the provider boundary must never let an opaque YAML value wire up an arbitrary adapter — so a fixture-backed fake adapter is injectable only through Python (`create_app(adapters=...)`), never through config. The launcher is the supported bridge for that injection.

Differences from the online mode:

- No `ANTHROPIC_API_KEY` or other provider credentials are required.
- Provider responses replay the checked-in fixtures under `tests/fixtures`, so the response text and usage tokens are deterministic rather than live model output.
- Route resolution, the advisor hold/inject/resume flow, strict-schema rejection, and error envelopes are identical to the online path.

After starting the launcher, skip to step 3 (configure Claude Code) and continue through steps 4-6.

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

## 3. Configure Claude Code

Verified operator note: Claude Code should use `ANTHROPIC_BASE_URL` as the gateway root address, without `/v1` in the environment variable value.

Set Claude Code to use the local gateway root:

```bash
export ANTHROPIC_BASE_URL=http://127.0.0.1:8000
```

Claude Code will then send Anthropic-compatible requests to the gateway's existing `/v1/messages` ingress route.

Expected pass signal: Claude Code is configured with the gateway root URL, and gateway traffic lands on the local `/v1/messages` endpoint instead of the default upstream base URL.

The gateway exposes no handler at the root path. A request to `http://127.0.0.1:8000/` returns `404` by design; Claude Code appends `/v1/messages` to the base URL itself, so the root 404 does not affect it. To confirm the gateway is live, POST to `/v1/messages` (step 4) or check the Uvicorn startup log from step 2. There is no health endpoint.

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

Run one expected failure request that proves gateway-owned validation and sanitized error behavior. The request sends a top-level `provider` field, which the gateway rejects before any provider call. Unknown top-level fields such as `provider` or `base_url` fall outside the strict `MessagesRequest` schema, which rejects extra fields, so the gateway returns an `invalid_request_error` rather than honoring the override:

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
- The rejection is an `invalid_request_error`: the unknown top-level field is denied by the strict request schema. This is distinct from the dedicated `unsupported_feature` guard that rejects feature fields such as `tools`, `tool_choice`, and `thinking` before any provider call.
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
