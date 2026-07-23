"""Backward-compatible offline Claude smoke server launcher.

The reusable package runner powers the installed CLI; this script only preserves
its documented source-tree server-launch path for existing operator workflows.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from llm_gateway_advisor.cli_smoke import create_offline_app


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Serve the package-owned offline Claude smoke app.",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(list(argv) if argv is not None else None)

    import uvicorn

    uvicorn.run(create_offline_app(), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
