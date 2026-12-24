"""
Deterministic image fetch for the 1.7B agent.

The model invents /downloads/krishna_image_1.jpg. We never ask it to
download pictures: open Bing Images, snapshot, download N files, then
reply only with names that exist on disk.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote_plus

from backend.agent import config
from backend.mcp.mcp_server import dispatch
from backend.tools.browser_tool import browser_frame_event
from backend.memory.conversation_memory import add_assistant_message
from backend.research.image_search import (
    IMAGE_SKIP_COUNT,
    extract_image_count,
    looks_like_blog_thumbnail,
)

_FILENAME_RE = re.compile(r"Exact filename to use in markdown:\s*(\S+)")
_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(/downloads/([^)]+)\)")
_FILLER_RE = re.compile(
    r"\b("
    r"can\s+you|could\s+you|would\s+you|will\s+you|"
    r"i\s+want|i\s+need|i'?d\s+like|"
    r"show\s+me|show|please|the|a|an|of|for|me|"
    r"two|one|three|four|five|\d+|"
    r"picture\s+of|pictures\s+of|photo\s+of|photos\s+of|"
    r"image\s+of|images\s+of|"
    r"pictures|picture|photos|photo|images|image"
    r")\b",
    re.IGNORECASE,
)

_NO_PICTURE = (
    "I opened an image search but could not download a picture. Try asking again."
)


def downloads_dir() -> Path:
    return Path(config.DOWNLOADS_DIR)


def image_file_exists(filename: str) -> bool:
    name = (filename or "").strip().split("?")[0].replace("\\", "/").split("/")[-1]
    if not name or name in {".", ".."}:
        return False
    path = downloads_dir() / name
    try:
        path.resolve().relative_to(downloads_dir().resolve())
    except ValueError:
        return False
    return path.is_file() and path.stat().st_size > 0


def image_search_query(user_text: str) -> str:
    """Strip 'show me two images of' so Bing searches for the subject."""
    query = _FILLER_RE.sub(" ", user_text or "")
    query = re.sub(r"\s+", " ", query).strip(" .,:;!?")
    return (query or (user_text or "image").strip())[:80]


def bing_images_url(user_text: str) -> str:
    return "https://www.bing.com/images/search?q=" + quote_plus(
        image_search_query(user_text)
    )


def filename_from_download(result: str) -> str:
    match = _FILENAME_RE.search(result or "")
    if not match:
        return ""
    name = match.group(1).strip().strip("`\"'")
    return name if image_file_exists(name) else ""


def snapshot_image_indexes(snapshot_text: str) -> list[int]:
    candidates: list[tuple[int, str]] = []
    for line in (snapshot_text or "").splitlines():
        match = re.match(r"\[(\d+)\]\s+img\s+\"(.*)\"", line)
        if match:
            candidates.append((int(match.group(1)), match.group(2)))
    candidates = candidates[IMAGE_SKIP_COUNT:]
    candidates = [c for c in candidates if not looks_like_blog_thumbnail(c[1])]
    return [index for index, _alt in candidates]


def build_image_reply(subject: str, filenames: list[str]) -> str:
    existing = [name for name in filenames if image_file_exists(name)]
    if not existing:
        return _NO_PICTURE
    pics = "\n".join(f"![{subject}](/downloads/{name})" for name in existing)
    return f"Here are pictures of {subject}:\n\n{pics}"


def strip_missing_download_markdown(text: str) -> str:
    """Drop ![…](/downloads/missing.jpg) so the UI never 404s."""

    def keep(match: re.Match[str]) -> str:
        return match.group(0) if image_file_exists(match.group(2)) else ""

    cleaned = _MD_IMAGE_RE.sub(keep, text or "")
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def finish_answer(text: str) -> str:
    cleaned = strip_missing_download_markdown(text)
    if not cleaned:
        cleaned = "I could not find a real downloaded file for that."
    add_assistant_message(cleaned)
    return cleaned


def iter_image_fetch(user_message: str) -> Iterator[dict[str, Any]]:
    """Run Bing Images → snapshot → N downloads. Never trusts the LLM for files."""
    count = extract_image_count(user_message)
    subject = image_search_query(user_message)
    url = bing_images_url(user_message)

    yield {"type": "thought", "text": f"Looking up pictures of {subject}."}
    yield {"type": "tool_call", "name": "open_page", "args": {"url": url}}
    opened = dispatch("open_page", {"url": url}, approved=True)
    yield {"type": "tool_result", "name": "open_page", "result": opened[:800]}
    frame = browser_frame_event("open_page")
    if frame:
        yield frame

    if (opened or "").startswith("Error"):
        lowered = opened.lower()
        if "executable doesn't exist" in lowered or "playwright install" in lowered:
            text = finish_answer(
                "Playwright has no browser installed. In the project folder run "
                "`python -m playwright install chromium`, then try again."
            )
        else:
            text = finish_answer(_NO_PICTURE)
        yield {"type": "answer", "text": text}
        yield {"type": "done"}
        return

    yield {"type": "tool_call", "name": "snapshot_page", "args": {}}
    snapshot = dispatch("snapshot_page", {}, approved=True)
    yield {"type": "tool_result", "name": "snapshot_page", "result": snapshot[:800]}
    frame = browser_frame_event("snapshot_page")
    if frame:
        yield frame

    filenames: list[str] = []
    for index in snapshot_image_indexes(snapshot):
        if len(filenames) >= count:
            break
        yield {
            "type": "tool_call",
            "name": "download_item",
            "args": {"index": index},
        }
        result = dispatch("download_item", {"index": index}, approved=True)
        yield {"type": "tool_result", "name": "download_item", "result": result[:800]}
        frame = browser_frame_event("download_item")
        if frame:
            yield frame
        name = filename_from_download(result)
        if name and name not in filenames:
            filenames.append(name)

    text = finish_answer(build_image_reply(subject, filenames))
    yield {"type": "answer", "text": text}
    yield {"type": "done"}
