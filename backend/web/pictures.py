"""
Finding and saving real pictures for a topic.

Uses image search (through the ddgs package), so it does not depend on a
web page loading in the browser. Saved files go to the downloads folder,
which the chat page already knows how to show.
"""

import hashlib
import time
from pathlib import Path

import requests
from ddgs import DDGS

from backend.agent import config

MAX_PICTURES = 4
MAX_BYTES = 8 * 1024 * 1024  # skip huge files
MIN_BYTES = 4000  # tiny files are icons or error pages
FILE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def search_pictures(subject, wanted):
    """Image search results. Each one has 'image' and 'thumbnail' links."""
    for _ in range(2):  # the search package fails now and then, so try twice
        try:
            rows = DDGS().images(subject, max_results=wanted * 4)
            if rows:
                return rows
        except Exception:
            pass
        time.sleep(0.7)
    return []


def download(url):
    """Returns (data, file ending), or None if the link is not a real picture."""
    try:
        reply = requests.get(url, headers=HEADERS, timeout=10, stream=True)
        kind = reply.headers.get("content-type", "").split(";")[0].strip().lower()
        if not reply.ok or kind not in FILE_TYPES:
            return None
        data = reply.raw.read(MAX_BYTES + 1, decode_content=True)
    except requests.RequestException:
        return None
    if not MIN_BYTES <= len(data) <= MAX_BYTES:
        return None
    return data, FILE_TYPES[kind]


def save_pictures(subject, wanted):
    """Saves up to `wanted` pictures and returns their file names."""
    folder = Path(config.DOWNLOADS_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    names = []
    for row in search_pictures(subject, wanted):
        if len(names) >= wanted:
            break
        # the full picture is nicer, the thumbnail loads more reliably
        for url in (row.get("image"), row.get("thumbnail")):
            found = download(url) if url else None
            if not found:
                continue
            data, ending = found
            name = "picture_" + hashlib.sha1(data).hexdigest()[:10] + ending
            if name not in names:
                (folder / name).write_bytes(data)
                names.append(name)
            break
    return names
