# Claude Code Smoke Acceptance

This is the retained Claude Code acceptance path for the local Anthropic Messages-compatible gateway. It stays fixture-first and offline for automated verification: package-owned Python fake adapters drive the real `/v1/messages` ingress without a provider credential or network connection.

## Prepare the installed gateway

From the directory where you want to keep configuration, create and validate the packaged template:

```bash
llm-gateway-advisor init
llm-gateway-advisor validate-config gateway.yaml
```

For live local operator traffic, start the configured gateway:

```bash
llm-gateway-advisor serve --config gateway.yaml --host 127.0.0.1 --port 8000
```

The normal `serve` path uses only configured real provider adapters. Any provider credentials belong in the operator environment; do not paste them into shell history, documentation, issue reports, or logs.

## Configure Claude Code

Claude Code uses the gateway root, not a `/v1` suffix:

```bash
export ANTHROPIC_BASE_URL=http://127.0.0.1:8000
```

Claude Code appends `/v1/messages` itself, so the root base is required. The gateway root path returning `404` is expected; use `/v1/messages` to prove the ingress is live.

## Offline regression smoke

Run the installed, no-credential regression:

```bash
llm-gateway-advisor smoke --agent claude-code
```

This command makes no socket binding and no network call. Its package-owned Python implementation injects fake adapters through `create_app(adapters=...)`; YAML cannot select a fake adapter. It verifies:

- a non-stream response retains the configured route alias and usage;
- an advisor hold/result/resume stream stays on the public Messages contract and hides internal lifecycle markers;
- a strict-schema rejection remains gateway-owned and safe;
- all injected adapters record zero network calls.

For focused source-tree regression evidence, run:

```bash
uv run --extra dev pytest -q \
  tests/test_smoke_offline_launcher.py \
  tests/test_agent_smoke_acceptance.py
```

## Live operator boundary

The installed smoke is acceptance evidence, not a substitute for an operator's real Claude Code session. A live session can require real provider credentials and is intentionally outside automated regression. Keep the root-base `ANTHROPIC_BASE_URL` setting above when performing that separate operator check.
