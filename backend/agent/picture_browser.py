"""
Backup way to get pictures: open Bing Images in the browser and save the tiles.

Only used when the image search service finds nothing.
"""

import re
from pathlib import Path
from urllib.parse import quote_plus

from backend.agent import config
from backend.agent.browser_step import use_browser

FILENAME = re.compile(r"Exact filename to use in markdown:\s*(\S+)")
IMAGE_LINE = re.compile(r"\[(\d+)\]\s+img\s+\"(.*)\"")
SKIP_FIRST = 3  # the first few Bing tiles are logos and filters
QUESTION_WORDS = {"why", "does", "is", "when", "how", "what", "who", "are", "did"}


def file_exists(name):
    name = (name or "").strip().split("?")[0].replace("\\", "/").split("/")[-1]
    if not name or name in {".", ".."}:
        return False
    path = Path(config.DOWNLOADS_DIR) / name
    return path.is_file() and path.stat().st_size > 0


def picture_indexes(snapshot_text, wanted=1):
    """Snapshot numbers of the tiles that look like real pictures."""
    tiles = [(int(i), alt) for i, alt in IMAGE_LINE.findall(snapshot_text or "")]
    if len(tiles) > SKIP_FIRST + wanted:
        tiles = tiles[SKIP_FIRST:]  # with only a few tiles, skipping would leave nothing
    found = []
    for index, alt in tiles:
        words = alt.lower().split()
        if words and words[0] not in QUESTION_WORDS:  # blog thumbnails start like questions
            found.append(index)
    return found


def save_from_browser(subject, wanted):
    """Yields events. Returns the names of the pictures that were saved."""
    url = "https://www.bing.com/images/search?q=" + quote_plus(subject)
    opened = yield from use_browser("open_page", {"url": url})
    if opened.startswith(("Error", "Blocked")):
        return []
    snapshot = yield from use_browser("snapshot_page")
    names = []
    for index in picture_indexes(snapshot, wanted):
        if len(names) >= wanted:
            break
        result = yield from use_browser("download_item", {"index": index})
        found = FILENAME.search(result or "")
        name = found.group(1).strip("`\"'") if found else ""
        if name and file_exists(name) and name not in names:
            names.append(name)
    return names
