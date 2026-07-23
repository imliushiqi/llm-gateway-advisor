# OpenCode Chat Completions Acceptance

This guide configures OpenCode's OpenAI-compatible custom provider to use the local gateway's Chat Completions ingress. It is intentionally scoped to OpenCode Chat Completions acceptance. Codex remains deferred until Responses-wire work exists.

## Prepare the installed gateway

From the directory where you want to keep gateway configuration, initialize and validate the packaged template:

```bash
llm-gateway-advisor init
llm-gateway-advisor validate-config gateway.yaml
```

Start the dual-ingress gateway with that explicit configuration:

```bash
llm-gateway-advisor serve --config gateway.yaml --host 127.0.0.1 --port 8000
```

The OpenCode provider base is `http://127.0.0.1:8000/v1`, so its OpenAI-compatible requests land on `POST /v1/chat/completions`.

## Configure OpenCode

Copy the example in [opencode.jsonc](opencode.jsonc) into the applicable OpenCode configuration location. It uses the official custom-provider shape:

- `npm: "@ai-sdk/openai-compatible"`
- `options.baseURL: "http://127.0.0.1:8000/v1"`
- `options.apiKey: "{env:LLM_GATEWAY_TOKEN}"`
- the configured `glm51-with-gpt55-advisor` route alias

Set `LLM_GATEWAY_TOKEN` only when the gateway configuration enables token authentication. The example contains an environment reference, never a credential. Do not substitute a provider key for this gateway token.

## Offline acceptance evidence

Automated acceptance does not require an OpenCode executable, provider credentials, a live provider, or network access. Instead, injected Python fake adapters replay the locked Phase 9 fixtures through the real gateway route. The fixture matrix proves:

- non-stream text responses with OpenAI `choices` and `usage`;
- non-stream tool responses with null content and preserved tool-call ordering;
- successful text, advisor-lifecycle, and fragmented multi-tool streams ending with literal `[DONE]`;
- `stream_options.include_usage` emitting the final empty-choice usage frame before `[DONE]`;
- pre-stream error envelopes and mid-stream terminal error frames without Anthropic names or advisor lifecycle markers.

Run the installed Claude regression preparation and the gateway-side OpenCode contract anchors locally:

```bash
llm-gateway-advisor smoke --agent claude-code
uv run --extra dev pytest -q \
  tests/test_agent_smoke_acceptance.py \
  tests/test_chat_completions_contract.py \
  tests/test_chat_completions_errors.py \
  tests/test_chat_completions_streaming.py \
  tests/test_smoke_offline_launcher.py
```

`smoke` exercises only the package-owned Claude Messages regression. The OpenCode categories remain gateway-side fixture tests because they reuse the frozen Chat Completions fixtures under `tests/fixtures/chat_completions`; no client binary is launched or emulated.

## Compatibility boundary

The gateway accepts OpenCode through the OpenAI-compatible Chat Completions protocol only. It does not provide the OpenAI Responses API and this document makes no Codex compatibility claim. Live client sessions remain an operator-owned, credentialed integration check outside this offline acceptance contract.
