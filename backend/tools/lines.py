"""Finding and removing lines of a text file: "delete the second one", "remove bread"."""

import re

from backend.tools.places import pointed_at

NUMBERED = re.compile(r"^\s*\d+[.)]\s+")


def pieces_of(text):
    """The lines of a text, or the parts of a list written on one line ("milk, eggs, bread")."""
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) == 1 and "," in text:
        return [piece.strip() for piece in lines[0].split(",") if piece.strip()]
    return lines


def nth_line(message, text):
    """The line the person points at by its place, or ""."""
    return pointed_at(message, pieces_of(text)) or ""


def renumbered(lines):
    """A list "1. 2. 3." counts on correctly after a line has gone."""
    if not all(NUMBERED.match(line) for line in lines if line.strip()):
        return lines
    number, out = 0, []
    for line in lines:
        number += bool(line.strip())
        out.append(NUMBERED.sub(f"{number}. ", line) if line.strip() else line)
    return out


def without_lines(text, target):
    """The text without the lines that hold the target. When the target is one piece of a
    single long line ("milk, eggs, bread"), only that piece goes."""
    lines = text.splitlines()
    gone = {line.strip().lower() for line in target.splitlines() if line.strip()}
    kept = [line for line in lines if not any(piece in line.lower() for piece in gone)]
    if len(text.strip().splitlines()) == 1 and "," in text:
        return ", ".join(piece for piece in pieces_of(text) if piece.lower() not in gone) + "\n"
    return "".join(line + "\n" for line in renumbered(kept))
