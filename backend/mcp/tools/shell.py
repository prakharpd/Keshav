"""Restricted terminal tool. Cwd is the workspace; timeout 30s; HITL is in guard.py."""

from __future__ import annotations

import subprocess

from backend.agent import config

_TIMEOUT = 30
_OUTPUT_LIMIT = 4000


def execute_bash(command: str) -> str:
    if not command or not str(command).strip():
        return "Error: command is required"
    try:
        completed = subprocess.run(
            command,
            shell=True,
            cwd=str(config.WORKSPACE),
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return f"Error: command timed out after {_TIMEOUT}s"
    except OSError as exc:
        return f"Error: {exc}"

    chunks = []
    if completed.stdout:
        chunks.append(completed.stdout)
    if completed.stderr:
        chunks.append(completed.stderr)
    body = "".join(chunks).strip() or "(no output)"
    if len(body) > _OUTPUT_LIMIT:
        body = body[:_OUTPUT_LIMIT] + "\n… truncated"
    if completed.returncode != 0:
        return f"exit {completed.returncode}\n{body}"
    return body


def run_terminal_command(command: str) -> str:
    return execute_bash(command)
