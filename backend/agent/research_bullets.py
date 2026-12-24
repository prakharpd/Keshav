"""
The last touches on the bullet points of the report. All done by code:
the strongest facts first, not too many, and a mark after each one that
says how many independent sites back it.
"""

import re

from backend.web.sources import site_key


def is_bullet(line):
    return line.lstrip().startswith(("-", "*"))


def sites_cited(line, book):
    numbers = {int(n) for n in re.findall(r"\[(\d{1,2})\]", line) if 1 <= int(n) <= len(book)}
    return {site_key(book.sources[n - 1].url) for n in numbers}


def rank_bullets(report, book, maximum):
    """Sort each run of bullets so facts backed by more sites come first, then cut the run."""
    run, out = [], []
    for line in report.splitlines() + [""]:
        if is_bullet(line):
            run.append(line)
            continue
        run.sort(key=lambda bullet: -len(sites_cited(bullet, book)))
        out.extend(run[:maximum])
        run = []
        out.append(line)
    return "\n".join(out[:-1])


def add_badges(report, book):
    """After each bullet, say how many independent sites back it."""
    lines = []
    for line in report.splitlines():
        sites = sites_cited(line, book) if is_bullet(line) else set()
        if len(sites) >= 2:
            line = line.rstrip() + f" ✔ {len(sites)} independent sites"
        elif len(sites) == 1:
            line = line.rstrip() + " ⚠ one source only"
        lines.append(line)
    return "\n".join(lines)
