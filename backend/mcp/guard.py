"""
Human-in-the-loop gate for destructive OS actions.

The 1.7B model will occasionally invent `rm -rf` or a curl|bash pipe.
Those never run until the user approves them in the UI.
"""

from __future__ import annotations

import re
from typing import Any

# Shell / command text that must pause for approval.
_DESTRUCTIVE = re.compile(
    r"(?i)"
    r"\b("
    r"rm|del|rmdir|erase|format|mkfs|"
    r"shutdown|reboot|poweroff|halt|"
    r"regedit|diskpart|bcdedit|taskkill|"
    r"Stop-Process|Remove-Item|"
    r"reg\s+(delete|add)|rd\s+/|"
    r"git\s+push|git\s+reset\s+--hard|git\s+clean|"
    r"drop\s+table|truncate"
    r")\b"
    r"|curl\s+[^\n]*\|\s*(ba)?sh"
    r"|wget\s+[^\n]*\|\s*(ba)?sh"
    r"|Invoke-Expression|iex\s*\("
    r"|Start-Process.*-Verb\s+RunAs"
)

_WRITE_TOOLS = frozenset({"ls_write", "ls_edit_patch"})
_SHELL_TOOLS = frozenset({"execute_bash", "run_terminal_command"})


def needs_approval(name: str, args: dict[str, Any] | None = None) -> str | None:
    """Return a reason string if this call must wait for the user, else None."""
    args = args or {}
    if name in _SHELL_TOOLS:
        command = str(args.get("command") or args.get("cmd") or "")
        if _DESTRUCTIVE.search(command):
            return f"Destructive command needs your OK: {command[:240]}"
    if name in _WRITE_TOOLS:
        path = str(args.get("path") or "")
        lowered = path.replace("\\", "/").lower()
        if lowered.endswith(".env") or "/.env" in lowered:
            return f"Writing secrets file {path} needs your OK."
    return None
