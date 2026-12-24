"""
Skills: folders in support/skills with a SKILL.md file (the open agentskills.io
format). A skill is extra instructions for one kind of job. It is used when the
message starts with /its-name, or clearly matches its description.
"""

from backend import config
from backend.web.text import tokens

FOLDER = config.SUPPORT_DIR / "skills"  # yours
BUILT_IN = config.ROOT / "skills"  # come with the app
SHARED_WORDS = 3  # words a message must share with a description
MOST_TEXT = 3000


def read_skill(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    head, body = {}, text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            body = parts[2]
            pairs = (line.split(":", 1) for line in parts[1].splitlines() if ":" in line)
            head = {key.strip(): value.strip().strip("\"'") for key, value in pairs}
    return {"name": head.get("name") or path.parent.name, "description": head.get("description", ""),
            "body": body.strip()[:MOST_TEXT]}


def all_skills():
    paths = sorted(FOLDER.glob("*/SKILL.md")) + sorted(BUILT_IN.glob("*/SKILL.md"))
    return [read_skill(path) for path in paths]


def find(name):
    return next((skill for skill in all_skills() if skill["name"] == name), None)


def as_notes(skill):
    return f"\n\nFollow this skill ({skill['name']}):\n{skill['body']}"


def notes_for(message):
    said = set(tokens(message))
    for skill in all_skills():
        if len(said & set(tokens(skill["description"]))) >= SHARED_WORDS:
            return as_notes(skill)
    return ""
