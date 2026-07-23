from __future__ import annotations

import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _offline_environment() -> dict[str, str]:
    keep = ("PATH", "HOME", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT")
    environment = {key: os.environ[key] for key in keep if key in os.environ}
    environment["UV_OFFLINE"] = "1"
    environment.pop("PYTHONPATH", None)
    return environment


def _build_local_wheel(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    result = subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(dist)],
        cwd=ROOT,
        env=_offline_environment(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    wheels = list(dist.glob("llm_gateway_advisor-*.whl"))
    assert len(wheels) == 1
    return wheels[0].resolve()


def _tool_run(wheel: Path, cwd: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "uv",
            "tool",
            "run",
            "--offline",
            "--from",
            str(wheel),
            "llm-gateway-advisor",
            *arguments,
        ],
        cwd=cwd,
        env=_offline_environment(),
        capture_output=True,
        text=True,
        check=False,
    )


def test_local_wheel_offline_tool_runs_from_empty_cwd(tmp_path: Path) -> None:
    wheel = _build_local_wheel(tmp_path)
    empty_cwd = tmp_path / "empty-cwd"
    empty_cwd.mkdir()

    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())

    assert any(name.endswith(".dist-info/entry_points.txt") for name in names)
    assert "llm_gateway_advisor/resources/templates/gateway.example.yaml" in names
    assert "llm_gateway_advisor/resources/fixtures/executor/success.basic.json" in names
    assert "llm_gateway_advisor/resources/fixtures/executor/stream-tool-use-advisor-hold.json" in names
    assert "llm_gateway_advisor/resources/fixtures/advisor/non-stream-text-minimal.json" in names
    assert not any("tests/fixtures" in name for name in names)

    validate = _tool_run(wheel, empty_cwd, "validate-config")
    assert validate.returncode == 0, validate.stderr
    assert "config validation passed" in validate.stdout

    smoke = _tool_run(wheel, empty_cwd, "smoke", "--agent", "claude-code")
    assert smoke.returncode == 0, smoke.stderr
    assert "claude-code non-stream: passed" in smoke.stdout
    assert "claude-code advisor-resume: passed" in smoke.stdout
    assert "claude-code safe-rejection: passed" in smoke.stdout
    assert "claude-code network-free: passed" in smoke.stdout


@pytest.mark.parametrize("variable", ("PYTHONPATH", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_GATEWAY_TOKEN"))
def test_offline_child_environment_excludes_checkout_and_credentials(variable: str) -> None:
    environment = _offline_environment()

    assert variable not in environment
    assert environment["UV_OFFLINE"] == "1"
