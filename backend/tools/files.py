"""Looking at files: read one, or list a folder."""

from backend.tools.base import Result
from backend.tools.paths import OFF_LIMITS, pick_file, safe_path, shown, typed_name
from backend.tools.words import words

MOST_TEXT = 6000
MOST_NAMES = 200
NEEDS_THINKING = words(r"summar\w*|explain|how many|which|find|translate|is there|count|meaning|why|compare|what does")


def read_file(args, turn):
    asked = args["input"] or ""
    if asked == turn.message or len(asked.split()) > 6:
        asked = ""  # a sentence, not a file name
    if not (asked or typed_name(turn.message) or turn.session.files()):
        return Result("No file named", ok=False, reply="Which file do you mean?")
    path = pick_file(asked, turn)
    if path.is_dir():
        return list_files({"input": str(path)}, turn)
    if not path.is_file():
        return Result(f"No file {shown(path)}", ok=False,
                      reply=f"I could not find `{shown(path)}` in the working folder.")
    text = path.read_text(encoding="utf-8", errors="replace")
    name, part = shown(path), text[:max(MOST_TEXT, turn.limits.evidence_chars)]
    if NEEDS_THINKING.search(turn.message):
        number = turn.add_source(name, "")
        return Result(part, evidence=f"[{number}] file {name}\n{part}", files=[name])
    body = part.rstrip() or "(the file is empty)"
    return Result(part, reply=f"Here is what is in `{name}`:\n\n```\n{body}\n```", files=[name])


def list_files(args, turn):
    name = (args["input"] or ".").strip()
    try:
        folder = safe_path(name)
    except ValueError:
        folder = safe_path(".")
    if not folder.is_dir():
        folder = safe_path(".")
    children = sorted(folder.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    names = [c.name + ("/" if c.is_dir() else "") for c in children if c.name.lower() not in OFF_LIMITS]
    text = "\n".join(names[:MOST_NAMES]) or "(empty)"
    where = shown(folder) if shown(folder) != "." else "the working folder"
    return Result(text, reply=f"In {where}:\n\n```\n{text}\n```")
