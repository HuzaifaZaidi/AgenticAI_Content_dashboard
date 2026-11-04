"""PreToolUse guard.

Deterministic rules that instructions alone cannot guarantee:
- no global pip installs (use the project .venv)
- never stage .env
- never stage a commit that contains .env
- never read .env (its contents must not enter model context)

The hook reads Claude Code's JSON on stdin and, on a violation, prints a
permission-decision object that denies the tool call. Anything unexpected is
allowed so a bug in this script cannot brick the session.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

PIP_INSTALL = re.compile(
    r"(^|[;&|]\s*)(pip3?|python3?\s+-m\s+pip)\s+install\b", re.IGNORECASE
)
GIT_ADD_ENV = re.compile(r"\bgit\s+add\b[^;&|]*\.env(?![\w.])", re.IGNORECASE)
GIT_COMMIT = re.compile(r"\bgit\s+commit\b", re.IGNORECASE)


def deny(reason: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    sys.exit(0)


def staged_env_file() -> bool:
    try:
        result = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        return False
    for line in result.stdout.splitlines():
        name = line.strip()
        if name == ".env" or name.endswith("/.env"):
            return True
    return False


def is_env_file(path: str) -> bool:
    name = Path(path).name
    return name == ".env" or (name.startswith(".env.") and name != ".env.example")


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return

    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input") or {}

    if tool == "Read":
        if is_env_file(str(tool_input.get("file_path", ""))):
            deny("Reading .env is blocked so secrets never enter model context.")
        return

    if tool != "Bash":
        return

    command = str(tool_input.get("command", ""))

    if PIP_INSTALL.search(command) and ".venv" not in command and "venv" not in command:
        deny("Install only into the project .venv: .venv/Scripts/python.exe -m pip install ...")
    if GIT_ADD_ENV.search(command):
        deny("Never stage .env. Add it to .gitignore instead.")
    if GIT_COMMIT.search(command) and staged_env_file():
        deny(".env is staged. Unstage it before committing: git restore --staged .env")


if __name__ == "__main__":
    main()
