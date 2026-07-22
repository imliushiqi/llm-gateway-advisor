from __future__ import annotations

import asyncio
import json
from pathlib import Path

from llm_gateway_advisor.ledger.sqlite import SQLiteSessionStore


def _write_config(tmp_path: Path, database_path: Path, *, backend: str = "sqlite") -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    config_path = tmp_path / "gateway.yaml"
    config_path.write_text(
        "\n".join(
            [
                "ledger:",
                f"  backend: {backend}",
                f"  database_path: {database_path}",
            ]
        ),
        encoding="utf-8",
    )
    return config_path


def _seed_ledger(database_path: Path) -> tuple[str, str]:
    async def seed() -> tuple[str, str]:
        store = SQLiteSessionStore(database_path)
        await store.open()
        try:
            first = await store.context_for_request({"thread_id": "thread-safe"})
            second = await store.context_for_request({"thread_id": "thread-empty"})
            assert first.gateway_session_id is not None
            assert second.gateway_session_id is not None
            await store.append_finalized(
                first.gateway_session_id,
                transcript={
                    "message_count": 1,
                    "content": "raw prompt content",
                    "nested": {"authorization": "Bearer header-secret"},
                },
                usage_summary={
                    "input_tokens": 2,
                    "output_tokens": 3,
                    "total_tokens": 5,
                    "nested": {"token": "nested token secret"},
                },
                provider_metadata={
                    "provider": "fake",
                    "model": "fake-model",
                    "provider_payload": {"content": "raw provider payload"},
                },
            )
            await store.append_finalized(
                first.gateway_session_id,
                transcript={"message_count": 2},
                usage_summary={"input_tokens": 7, "output_tokens": 11, "total_tokens": 18},
            )
            return first.gateway_session_id, second.gateway_session_id
        finally:
            await store.close()

    return asyncio.run(seed())


def _assert_no_sensitive_output(output: str) -> None:
    forbidden = (
        "thread-safe",
        "thread-empty",
        "authorization",
        "header-secret",
        "nested token secret",
        "raw prompt content",
        "raw provider payload",
        "provider_payload",
        "lookup_key",
        "api_key",
        "secret",
        "content",
        "messages",
    )
    assert all(value not in output.lower() for value in forbidden)


def test_ledger_sessions_lists_redacted_safe_projections(
    tmp_path: Path, capsys: object
) -> None:
    from llm_gateway_advisor.cli import main

    database_path = tmp_path / "ledger.db"
    config_path = _write_config(tmp_path, database_path)
    populated_session_id, empty_session_id = _seed_ledger(database_path)

    exit_code = main(["ledger", "sessions", str(config_path)])

    captured = capsys.readouterr()
    assert exit_code == 0
    output = json.loads(captured.out)
    assert output == {
        "sessions": [
            {
                "gateway_session_id": populated_session_id,
                "session_id_source": "gateway_generated",
                "usage_summary": {"input_tokens": 9, "output_tokens": 14, "total_tokens": 23},
            },
            {
                "gateway_session_id": empty_session_id,
                "session_id_source": "gateway_generated",
                "usage_summary": {},
            },
        ]
    }
    assert populated_session_id.startswith("gw_")
    assert empty_session_id.startswith("gw_")
    _assert_no_sensitive_output(captured.out + captured.err)


def test_ledger_session_shows_only_requested_aggregate_usage(
    tmp_path: Path, capsys: object
) -> None:
    from llm_gateway_advisor.cli import main

    database_path = tmp_path / "ledger.db"
    config_path = _write_config(tmp_path, database_path)
    populated_session_id, empty_session_id = _seed_ledger(database_path)

    exit_code = main(["ledger", "session", populated_session_id, str(config_path)])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert json.loads(captured.out) == {
        "gateway_session_id": populated_session_id,
        "usage_summary": {"input_tokens": 9, "output_tokens": 14, "total_tokens": 23},
    }
    assert empty_session_id not in captured.out
    _assert_no_sensitive_output(captured.out + captured.err)


def test_ledger_inspection_errors_are_safe_and_nonzero(tmp_path: Path, capsys: object) -> None:
    from llm_gateway_advisor.cli import main

    database_path = tmp_path / "ledger.db"
    config_path = _write_config(tmp_path, database_path)
    populated_session_id, _ = _seed_ledger(database_path)
    memory_config_path = _write_config(tmp_path / "memory", database_path, backend="memory")
    malformed_config_path = tmp_path / "malformed.yaml"
    malformed_config_path.write_text("ledger: [unterminated", encoding="utf-8")

    unknown_exit_code = main(["ledger", "session", "gw_unknown", str(config_path)])
    unknown_output = capsys.readouterr()
    memory_exit_code = main(["ledger", "sessions", str(memory_config_path)])
    memory_output = capsys.readouterr()
    malformed_exit_code = main(["ledger", "sessions", str(malformed_config_path)])
    malformed_output = capsys.readouterr()

    assert populated_session_id.startswith("gw_")
    assert unknown_exit_code != 0
    assert "session not found" in unknown_output.err.lower()
    assert memory_exit_code != 0
    assert "sqlite" in memory_output.err.lower()
    assert malformed_exit_code != 0
    assert "ledger inspection failed" in malformed_output.err.lower()
    for output in (unknown_output, memory_output, malformed_output):
        assert "traceback" not in (output.out + output.err).lower()
        _assert_no_sensitive_output(output.out + output.err)


def test_ledger_output_redacts_marker_candidates_in_safe_records(
    tmp_path: Path, capsys: object
) -> None:
    from llm_gateway_advisor.cli import main

    database_path = tmp_path / "ledger.db"
    config_path = _write_config(tmp_path, database_path)
    session_id, _ = _seed_ledger(database_path)

    exit_code = main(["ledger", "sessions", str(config_path)])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "[REDACTED]" not in captured.out
    _assert_no_sensitive_output(captured.out + captured.err)
    assert session_id in captured.out
