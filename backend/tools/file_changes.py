"""Writing and editing files. The reply shows the file as it really is afterwards."""

from backend.tools.base import Result
from backend.tools.lines import nth_line, without_lines
from backend.tools.paths import pick_file, safe_path, shown, typed_name

SHOWN_TEXT = 1500
WRITE_FIELDS = {"path": {"type": "string"}, "content": {"type": "string"}}
EDIT_FIELDS = {"path": {"type": "string"}, "how": {"type": "string", "enum": ["add", "replace", "remove"]},
               "text": {"type": "string"}, "old": {"type": "string"}}


def real_newlines(text):
    """Small models often write the two characters \\n instead of a new line."""
    text = text or ""
    return text.replace("\\n", "\n") if "\n" not in text else text


def without_echo(text, old):
    """Small models repeat what the file already says before the new part."""
    have = {line.strip().lower() for line in old.splitlines() if line.strip()}
    everything = " ".join(old.split()).lower()
    if "\n" not in text:  # "milk, eggs, bread" added to "milk, eggs"
        rest = text[len(everything):].lstrip(" ,;:") if everything and text.lower().startswith(everything) else ""
        return rest or text
    new = [line for line in text.splitlines()
           if line.strip().lower() not in have and " ".join(line.split()).lower() != everything]
    return "\n".join(new) or text


def named_path(args, turn):
    return safe_path(typed_name(turn.message) or args.get("path"))


def saved(path, text, old, verb):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    name, now = shown(path), path.read_text(encoding="utf-8")
    body = now.rstrip()[:SHOWN_TEXT] or "(empty)"
    return Result(f"{verb} {name}", reply=f"{verb} `{name}`. It now reads:\n\n```\n{body}\n```",
                  files=[name], undo=[(name, old)])


def overwrite_check(args, turn):
    path = named_path(args, turn)
    if path.is_file() and path.read_text(encoding="utf-8", errors="replace").strip():
        return f"This replaces everything in {shown(path)}."
    return ""


def write_file(args, turn):
    path = named_path(args, turn)
    old = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
    text = real_newlines(args.get("content")).rstrip("\n") + "\n"
    return saved(path, text, old, "Created" if old is None else "Rewrote")


def edit_file(args, turn):
    path = pick_file(args.get("path"), turn)
    how, text = args.get("how", "add"), real_newlines(args.get("text")).strip("\n")
    if not path.is_file():
        if how != "add":
            return failed(path, "it does not exist")
        return saved(path, text + "\n", None, "Created")
    old = path.read_text(encoding="utf-8", errors="replace")
    if how == "add":
        text = without_echo(text, old)
        return saved(path, (old.rstrip("\n") + "\n" + text).lstrip("\n") + "\n", old, "Updated")
    target = (args.get("old") or "").strip("\n")
    if how == "remove":
        target = nth_line(turn.message, old) or next((t for t in (target, text) if t and t.lower() in old.lower()), "")
        left = without_lines(old, target) if target else old
        return saved(path, left, old, "Updated") if left.strip() != old.strip() else failed(path, "I could not find that in it")
    if not target or target.lower() not in old.lower():
        return failed(path, f"I could not find “{target}” in it")
    start = old.lower().index(target.lower())
    return saved(path, old[:start] + text + old[start + len(target):], old, "Updated")


def failed(path, why):
    return Result(why, ok=False, reply=f"I did not change `{shown(path)}`: {why}.")
