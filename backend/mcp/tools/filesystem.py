"""Workspace-scoped filesystem tools (ls_read / ls_write / ls_edit_patch / ls_list)."""

from __future__ import annotations

from pathlib import Path

from backend.agent import config

_BLOCKED_NAMES = {".env"}
_BLOCKED_PARTS = {".venv", ".git", "voice_models", "node_modules"}
_MAX_READ = 8000


def _workspace() -> Path:
    return Path(config.WORKSPACE).resolve()


def safe_path(path: str) -> Path:
    """Resolve path inside the workspace. Raises ValueError otherwise."""
    if not path or not str(path).strip():
        raise ValueError("path is required")
    raw = Path(path)
    workspace = _workspace()
    resolved = (workspace / raw).resolve() if not raw.is_absolute() else raw.resolve()
    try:
        resolved.relative_to(workspace)
    except ValueError as exc:
        raise ValueError(f"path is outside the workspace: {path}") from exc
    parts = {p.lower() for p in resolved.parts}
    if resolved.name.lower() in _BLOCKED_NAMES or parts & {p.lower() for p in _BLOCKED_PARTS}:
        raise ValueError(f"path is blocked: {path}")
    return resolved


def ls_list(path: str = ".") -> str:
    target = safe_path(path)
    if not target.exists():
        return f"Error: {path} does not exist"
    if not target.is_dir():
        return f"Error: {path} is not a directory"
    lines = []
    for child in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        if child.name in _BLOCKED_NAMES or child.name in _BLOCKED_PARTS:
            continue
        lines.append(child.name + ("/" if child.is_dir() else ""))  # a trailing / marks a folder
        if len(lines) >= 200:
            lines.append("… truncated")
            break
    return ("Folders end with /\n" + "\n".join(lines)) if lines else "(empty)"


def ls_read(path: str) -> str:
    target = safe_path(path)
    if not target.exists():
        return f"Error: {path} does not exist"
    if target.is_dir():
        return ls_list(path)
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return f"Error: {exc}"
    if len(text) > _MAX_READ:
        return text[:_MAX_READ] + "\n… truncated"
    return text


def ls_write(path: str, content: str = "") -> str:
    target = safe_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content if content is not None else "", encoding="utf-8")
    return f"Successfully wrote {target}"


def ls_edit_patch(path: str, old_string: str = "", new_string: str = "") -> str:
    target = safe_path(path)
    if not target.exists() or not target.is_file():
        return f"Error: {path} is not an existing file"
    if not old_string:
        return "Error: old_string is required"
    text = target.read_text(encoding="utf-8", errors="replace")
    count = text.count(old_string)
    if count == 0:
        return "Error: old_string was not found in the file"
    if count > 1:
        return f"Error: old_string matched {count} times — make it unique"
    target.write_text(text.replace(old_string, new_string, 1), encoding="utf-8")
    return f"Successfully patched {target}"
