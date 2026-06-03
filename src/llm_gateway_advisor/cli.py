"""Operator CLI entrypoints for llm-gateway-advisor."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from llm_gateway_advisor.config.settings import load_settings
from llm_gateway_advisor.config.validate import ConfigValidationError, validate_settings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="llm_gateway_advisor")
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate_parser = subparsers.add_parser("validate-config", help="dry-run validate gateway configuration")
    validate_parser.add_argument("path", nargs="?", help="path to gateway YAML config")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "validate-config":
        return _validate_config(args.path)
    return 2


def _validate_config(path: str | None) -> int:
    try:
        settings = load_settings(Path(path) if path is not None else None)
        diagnostics = validate_settings(settings)
    except (ConfigValidationError, ValidationError, ValueError) as exc:
        print("config validation failed", file=sys.stderr)
        for line in str(exc).splitlines():
            print(f"- {line}", file=sys.stderr)
        return 1

    print("config validation passed")
    for diagnostic in diagnostics:
        print(f"- {diagnostic}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
