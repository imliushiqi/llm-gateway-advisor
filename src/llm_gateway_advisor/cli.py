"""Operator CLI entrypoints for llm-gateway-advisor."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import uvicorn
from pydantic import ValidationError

from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.resources import ConfigPathError, packaged_template_text
from llm_gateway_advisor.config.settings import load_settings
from llm_gateway_advisor.config.validate import ConfigValidationError, validate_settings
from llm_gateway_advisor.cli_smoke import run_offline_smoke
from llm_gateway_advisor.ledger.sqlite import SQLiteSessionStore
from llm_gateway_advisor.observability.logging import redact_value


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="llm_gateway_advisor")
    subparsers = parser.add_subparsers(dest="command", required=True)
    init_parser = subparsers.add_parser("init", help="create a gateway configuration from the packaged template")
    init_parser.add_argument("target", nargs="?", default="gateway.yaml", help="configuration path to create")

    serve_parser = subparsers.add_parser("serve", help="run the configured dual-ingress gateway")
    serve_parser.add_argument("--config", type=Path, help="path to gateway YAML config")
    serve_parser.add_argument("--host", default="127.0.0.1", help="host interface to bind")
    serve_parser.add_argument("--port", type=int, default=8000, help="port to bind")

    validate_parser = subparsers.add_parser("validate-config", help="dry-run validate gateway configuration")
    validate_parser.add_argument("path", nargs="?", help="legacy path to gateway YAML config")
    validate_parser.add_argument("--config", type=Path, help="path to gateway YAML config")

    smoke_parser = subparsers.add_parser("smoke", help="run the offline acceptance smoke suite")
    smoke_parser.add_argument("--agent", choices=("claude-code", "all"), default="all")
    smoke_parser.add_argument("--config", type=Path, help="path to gateway YAML config")

    ledger_parser = subparsers.add_parser("ledger", help="inspect the configured durable session ledger")
    ledger_subparsers = ledger_parser.add_subparsers(dest="ledger_command", required=True)
    sessions_parser = ledger_subparsers.add_parser("sessions", help="list redacted ledger sessions")
    sessions_parser.add_argument("path", nargs="?", help="legacy path to gateway YAML config")
    sessions_parser.add_argument("--config", type=Path, help="path to gateway YAML config")
    session_parser = ledger_subparsers.add_parser("session", help="show redacted usage for one ledger session")
    session_parser.add_argument("gateway_session_id", help="gateway-generated session ID")
    session_parser.add_argument("path", nargs="?", help="legacy path to gateway YAML config")
    session_parser.add_argument("--config", type=Path, help="path to gateway YAML config")

    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "init":
        return _init_config(Path(args.target))
    if args.command == "serve":
        return _serve(args.config, args.host, args.port)
    if args.command == "validate-config":
        return _validate_config(args.config or (Path(args.path) if args.path is not None else None))
    if args.command == "smoke":
        try:
            settings = load_settings(args.config)
        except (ConfigPathError, ValidationError, ValueError, OSError):
            print("smoke failed: configuration unavailable", file=sys.stderr)
            return 1
        return run_offline_smoke(args.agent, settings=settings)
    if args.command == "ledger":
        return _inspect_ledger(
            args.ledger_command,
            args.config or (Path(args.path) if args.path is not None else None),
            getattr(args, "gateway_session_id", None),
        )
    return 2


def _init_config(target: Path) -> int:
    try:
        with target.open("x", encoding="utf-8") as destination:
            destination.write(packaged_template_text())
    except FileExistsError:
        print(f"configuration already exists: {target}", file=sys.stderr)
        return 1
    except OSError:
        print("configuration initialization failed", file=sys.stderr)
        return 1

    print(f"created configuration: {target}")
    return 0


def _serve(path: Path | None, host: str, port: int) -> int:
    try:
        settings = load_settings(path)
        validate_settings(settings)
    except (ConfigPathError, ConfigValidationError, ValidationError, ValueError, OSError) as exc:
        print("gateway startup failed", file=sys.stderr)
        for line in str(exc).splitlines():
            print(f"- {line}", file=sys.stderr)
        return 1

    uvicorn.run(create_app(settings=settings), host=host, port=port)
    return 0


def _validate_config(path: Path | None) -> int:
    try:
        settings = load_settings(path)
        diagnostics = validate_settings(settings)
    except (ConfigPathError, ConfigValidationError, ValidationError, ValueError, OSError) as exc:
        print("config validation failed", file=sys.stderr)
        for line in str(exc).splitlines():
            print(f"- {line}", file=sys.stderr)
        return 1

    print("config validation passed")
    for diagnostic in diagnostics:
        print(f"- {diagnostic}")
    return 0


def _inspect_ledger(
    command: str, path: Path | None, gateway_session_id: str | None
) -> int:
    try:
        settings = load_settings(path)
    except (ConfigPathError, OSError, ValueError):
        print("ledger inspection failed: could not load configuration", file=sys.stderr)
        return 1

    if settings.ledger.backend != "sqlite":
        print("ledger inspection requires the configured sqlite backend", file=sys.stderr)
        return 1

    try:
        result = asyncio.run(
            _read_ledger(command, settings.ledger.database_path, gateway_session_id)
        )
    except Exception:
        print("ledger inspection failed: durable ledger is unavailable", file=sys.stderr)
        return 1

    if result is None:
        print("ledger session not found", file=sys.stderr)
        return 1

    print(json.dumps(redact_value(result), sort_keys=True, default=str))
    return 0


async def _read_ledger(
    command: str, database_path: Path, gateway_session_id: str | None
) -> dict[str, Any] | None:
    store = SQLiteSessionStore(database_path)
    try:
        await store.open()
        if command == "sessions":
            sessions = await store.list_sessions()
            return {
                "sessions": [
                    {
                        "gateway_session_id": session.gateway_session_id,
                        "session_id_source": session.session_id_source,
                        "usage_summary": dict(session.usage_summary),
                    }
                    for session in sessions
                ]
            }
        summary = await store.session_usage_summary(gateway_session_id)
        if summary is None:
            return None
        return {
            "gateway_session_id": summary.gateway_session_id,
            "usage_summary": dict(summary.usage_summary),
        }
    finally:
        await store.close()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
