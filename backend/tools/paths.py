"""Turns a file name from the person or the model into a real path inside the working folder."""

import os
import re
from pathlib import Path

from backend import config
from backend.tools.words import FILE_NAME, POINTS_BACK

OFF_LIMITS = {".env", ".git", ".venv", "node_modules", "browser_profile", "voice_models"}
MOST_FILES = 5000
IN_FOLDER = re.compile(r"\b(?:in|inside|into|under|to)\s+(?:the\s+)?(?:folder\s+)?([\w\-.]+(?:[/\\][\w\-.]+)+|[\w\-]+(?=\s+folder))")


def typed_name(message):
    """The file name in the message, inside the folder the person named. "" if there is none."""
    found = FILE_NAME.search(message)
    if not found:
        return ""
    name, folder = found.group(0), IN_FOLDER.search(message)
    if folder and "/" not in name and "\\" not in name and folder.group(1) != name:
        name = f"{folder.group(1).rstrip('.')}/{name}"
    return name


def safe_path(name):
    name = (name or "").strip().strip("\"'`").lstrip("/\\")  # "/notes.txt" means in the folder
    if not name:
        raise ValueError("No file name was given.")
    root = config.WORKSPACE
    path = (root / name).resolve()  # a full path stays a full path
    if path != root and root not in path.parents:
        raise ValueError(f"{name} is outside the working folder.")
    if {part.lower() for part in path.relative_to(root).parts} & OFF_LIMITS:
        raise ValueError(f"{name} is off limits.")
    return path


def shown(path):
    return path.relative_to(config.WORKSPACE).as_posix()


def find_by_name(name):
    """The first file in the working folder with this name, or None."""
    wanted, seen = Path(name).name.lower(), 0
    for folder, folders, files in os.walk(config.WORKSPACE):
        folders[:] = [f for f in folders if f.lower() not in OFF_LIMITS]
        for file in files:
            if file.lower() == wanted:
                return Path(folder) / file
        seen += len(files)
        if seen > MOST_FILES:
            break
    return None


def pick_file(name, turn):
    """The file the person most likely means: the one they typed, the model's guess,
    or the last one used when they say "it" or "that file"."""
    typed = typed_name(turn.message)
    recent = turn.session.files()
    if typed:
        name = typed
    elif recent and (not name or POINTS_BACK.search(turn.message) or not safe_path(name).exists()):
        name = recent[-1]
    path = safe_path(name)
    return path if path.exists() else find_by_name(name) or path
