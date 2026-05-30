#!/usr/bin/env python3
"""Static verifier for Phase 0 draft fixture completeness.

This is a planning-only check. It validates manifest metadata and referenced
fixture files; it does not execute a gateway, provider adapter, or SSE endpoint.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = ROOT / "fixtures"
MANIFEST = FIXTURE_DIR / "manifest.yaml"


def fail(message: str) -> None:
    raise SystemExit(message)


def read(path: Path) -> str:
    if not path.exists():
        fail(f"missing file: {path.relative_to(ROOT)}")
    return path.read_text(encoding="utf-8")


def manifest_blocks(text: str) -> list[str]:
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.startswith("  - fixture_id:"):
            if current:
                blocks.append("\n".join(current))
            current = [line]
        elif current:
            current.append(line)
    if current:
        blocks.append("\n".join(current))
    return blocks


def scalar(block: str, key: str) -> str | None:
    prefix = f"    {key}: "
    first_prefix = f"  - {key}: "
    for line in block.splitlines():
        if line.startswith(prefix):
            return line[len(prefix) :].strip()
        if line.startswith(first_prefix):
            return line[len(first_prefix) :].strip()
    return None


def list_values(block: str, key: str) -> list[str]:
    lines = block.splitlines()
    values: list[str] = []
    in_section = False
    for line in lines:
        if line == f"    {key}:":
            in_section = True
            continue
        if in_section:
            if line.startswith("      - "):
                values.append(line.removeprefix("      - ").strip())
            elif line.startswith("    ") and not line.startswith("      "):
                break
    return values


def require_scalar(block: str, key: str, context: str) -> str:
    value = scalar(block, key)
    if value is None:
        fail(f"{context} missing {key}")
        raise AssertionError("unreachable")
    return value


def require_token(text: str, token: str, source: str) -> None:
    if token not in text:
        fail(f"{source} missing token: {token}")


def main() -> int:
    manifest = read(MANIFEST)
    blocks = manifest_blocks(manifest)
    if not blocks:
        fail("manifest has no fixture entries")

    seen: set[str] = set()
    for block in blocks:
        fixture_id = require_scalar(block, "fixture_id", "manifest entry")
        if fixture_id in seen:
            fail(f"duplicate fixture_id: {fixture_id}")
        seen.add(fixture_id)

        fixture_file = require_scalar(block, "fixture_file", fixture_id)
        fixture_text = read(FIXTURE_DIR / fixture_file)

        requirements = list_values(block, "covered_requirements")
        if not requirements:
            fail(f"{fixture_id} missing covered_requirements")
        for requirement in requirements:
            if not requirement.startswith("R") or not requirement[1:].isdigit():
                fail(f"{fixture_id} invalid requirement id: {requirement}")
            require_token(fixture_text, requirement, fixture_file)

        require_token(fixture_text, f"fixture_id: {fixture_id}", fixture_file)

        stream_value = scalar(block, "stream")
        if stream_value == "true":
            assertions = list_values(block, "ordering_assertions")
            if not assertions:
                fail(f"{fixture_id} stream fixture missing ordering_assertions")
            for token in ["message_start", "message_stop"]:
                require_token(fixture_text, token, fixture_file)
            if fixture_id == "stream_tool_use_with_advisor_hold":
                for token in ["advisor_hold", "advisor_result_injected", "executor_resume"]:
                    require_token(fixture_text, token, fixture_file)
            require_token(fixture_text, "ordering_assertions:", fixture_file)

    required_ids = {
        "non_stream_text_minimal",
        "stream_text_minimal",
        "stream_tool_use_with_advisor_hold",
        "provider_error_normalized",
        "unknown_stop_reason_preserved",
    }
    missing = required_ids - seen
    if missing:
        fail(f"manifest missing required fixture ids: {', '.join(sorted(missing))}")

    print(f"phase 0 fixture manifest ok ({len(blocks)} fixtures)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
