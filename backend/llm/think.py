"""
Clean up what models print: hidden <think> blocks, and JSON inside text.
"""


import json
import re
from typing import Any, Iterator


_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)

_THINK_OPEN_TAIL = re.compile(r"<think>.*\Z", re.DOTALL | re.IGNORECASE)

_THINK_TAG = re.compile(r"</?think>", re.IGNORECASE)
# qwen3's on/off switch, which small models like to repeat
_SWITCH = re.compile(r"(?<![\w.])/(no_)?think\b", re.IGNORECASE)


def strip_think(text: str) -> str:
    """Remove <think>…</think> blocks some models print before the answer."""
    cleaned = _THINK_BLOCK.sub("", text or "")
    cleaned = _THINK_OPEN_TAIL.sub("", cleaned)
    cleaned = _THINK_TAG.sub("", cleaned)
    return _SWITCH.sub("", cleaned).strip()


def parse_json(text: str) -> Any:
    """Find the first JSON object/array in a model reply. Returns None if there is none."""
    body = strip_think(text)
    fenced = re.search(r"```(?:json)?\s*(.*?)```", body, re.DOTALL | re.IGNORECASE)
    if fenced:
        body = fenced.group(1)
    decoder = json.JSONDecoder()
    for match in re.finditer(r"[\{\[]", body):
        try:
            value, _end = decoder.raw_decode(body[match.start():])
        except ValueError:
            continue
        return value
    return None


def stream_without_think(pieces: Iterator[str]) -> Iterator[str]:
    """Hide <think> blocks in a stream of text pieces."""
    buffer = ""
    inside = False
    for piece in pieces:
        buffer += piece
        while True:
            if inside:
                end = buffer.lower().find("</think>")
                if end == -1:
                    buffer = buffer[-8:]  # keep a tail in case the tag is split
                    break
                buffer = buffer[end + len("</think>"):]
                inside = False
                continue
            start = buffer.lower().find("<think>")
            if start == -1:
                keep = len("<think>") - 1
                if len(buffer) > keep:
                    yield buffer[:-keep]
                    buffer = buffer[-keep:]
                break
            if start > 0:
                yield buffer[:start]
            buffer = buffer[start + len("<think>"):]
            inside = True
    if not inside and buffer:
        yield buffer
