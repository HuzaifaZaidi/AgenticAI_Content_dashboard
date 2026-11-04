import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).parents[1] / ".claude" / "hooks" / "guard.py"


def run_hook(payload) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=15,
    )


def bash(command: str):
    return {"tool_name": "Bash", "tool_input": {"command": command}}


def test_global_pip_install_is_denied():
    result = run_hook(bash("pip install requests"))
    assert "deny" in result.stdout


def test_python_m_pip_global_is_denied():
    result = run_hook(bash("python -m pip install requests"))
    assert "deny" in result.stdout


def test_venv_pip_install_is_allowed():
    result = run_hook(bash(".venv/Scripts/python.exe -m pip install -e ."))
    assert result.stdout.strip() == ""


def test_staging_env_is_denied():
    assert "deny" in run_hook(bash("git add .env")).stdout


def test_staging_env_example_is_allowed():
    assert run_hook(bash("git add .env.example")).stdout.strip() == ""


def test_reading_env_is_denied():
    payload = {"tool_name": "Read", "tool_input": {"file_path": "/project/.env"}}
    assert "deny" in run_hook(payload).stdout


def test_reading_env_example_is_allowed():
    payload = {"tool_name": "Read", "tool_input": {"file_path": "/project/.env.example"}}
    assert run_hook(payload).stdout.strip() == ""


def test_unrelated_commands_are_allowed():
    assert run_hook(bash("git status")).stdout.strip() == ""


def test_malformed_input_does_not_block():
    result = subprocess.run(
        [sys.executable, str(HOOK)],
        input="not json",
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == ""
