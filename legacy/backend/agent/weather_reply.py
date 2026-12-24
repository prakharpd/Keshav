"""
Deterministic live weather.

The model cannot be trusted with current temperature: it invents numbers
or paraphrases whatever Bing SERP chrome `read_page` dumped. This recipe
pulls a structured reading (wttr.in JSON) and replies only with those
fields. The in-app browser may open the same place so the user can see it.
"""

from __future__ import annotations

import re
from typing import Any, Iterator
from urllib.parse import quote

import requests

from backend.agent.image_reply import finish_answer
from backend.mcp.mcp_server import dispatch
from backend.tools.browser_tool import browser_frame_event

_WEATHER_RE = re.compile(
    r"\b("
    r"weather|forecast|humidity|celsius|fahrenheit|"
    r"how\s+hot|how\s+cold|how\s+warm|"
    r"is\s+it\s+raining|is\s+it\s+snowing|"
    r"temp\w*"
    r")\b",
    re.IGNORECASE,
)

_FILLER_RE = re.compile(
    r"\b("
    r"what(?:'s|\s+is)?|whats|how(?:'s|\s+is)?|how|"
    r"tell\s+me|please|"
    r"the|a|an|current|today|now|right\s+now|"
    r"weather|forecast|humidity|celsius|fahrenheit|"
    r"temp\w*|"
    r"in|at|for|of|me"
    r")\b",
    re.IGNORECASE,
)

_IN_PLACE_RE = re.compile(
    r"\b(?:in|at|for)\s+(.+)$",
    re.IGNORECASE,
)

_TEMP_C_RE = re.compile(r"(-?\d+)\s*°\s*C", re.IGNORECASE)

_NO_PLACE = "Which city should I check the weather for?"
_NO_READING = "I could not read a live temperature for that place. Try a city name."
_UA = {"User-Agent": "KeshavDesktopAgent/1.0"}


def is_weather_query(user_text: str) -> bool:
    return bool(_WEATHER_RE.search(user_text or ""))


def weather_location(user_text: str) -> str:
    text = (user_text or "").strip()
    match = _IN_PLACE_RE.search(text)
    source = match.group(1) if match else text
    place = _FILLER_RE.sub(" ", source)
    place = re.sub(r"\s+", " ", place).strip(" .,:;!?")
    return place[:60]


def weather_page_url(location: str) -> str:
    return "https://wttr.in/" + quote(location) + "?T"


def parse_weather_json(payload: dict, fallback_place: str) -> dict | None:
    current = (payload or {}).get("current_condition") or []
    if not current:
        return None
    row = current[0] or {}
    temp = row.get("temp_C")
    if temp is None or str(temp) == "":
        return None

    place = (fallback_place or "").title()
    area = ((payload or {}).get("nearest_area") or [{}])[0] or {}
    try:
        name = ((area.get("areaName") or [{}])[0] or {}).get("value") or ""
        region = ((area.get("region") or [{}])[0] or {}).get("value") or ""
        bits = [bit for bit in (name, region) if bit]
        if bits:
            place = ", ".join(bits)
    except Exception:
        pass

    desc = ""
    try:
        desc = ((row.get("weatherDesc") or [{}])[0] or {}).get("value") or ""
    except Exception:
        pass

    return {
        "place": place or "that location",
        "temp_c": str(temp),
        "feels_c": str(row.get("FeelsLikeC") or ""),
        "desc": desc,
        "humidity": str(row.get("humidity") or ""),
    }


def fetch_weather(location: str) -> dict | None:
    if not location:
        return None
    url = "https://wttr.in/" + quote(location) + "?format=j1"
    try:
        response = requests.get(url, timeout=10, headers=_UA)
        response.raise_for_status()
        return parse_weather_json(response.json(), location)
    except Exception:
        return None


def reading_from_page(text: str, location: str) -> dict | None:
    match = _TEMP_C_RE.search(text or "")
    if not match:
        return None
    return {
        "place": (location or "that location").title(),
        "temp_c": match.group(1),
        "feels_c": "",
        "desc": "",
        "humidity": "",
    }


def format_weather_reply(data: dict) -> str:
    place = data.get("place") or "that location"
    temp = data.get("temp_c") or ""
    if not temp:
        return _NO_READING
    lines = [f"**{place}** — **{temp}°C**"]
    extras = []
    feels = data.get("feels_c") or ""
    if feels and feels != temp:
        extras.append(f"feels like {feels}°C")
    if data.get("desc"):
        extras.append(data["desc"])
    if data.get("humidity"):
        extras.append(f"humidity {data['humidity']}%")
    if extras:
        lines.append(" · ".join(extras))
    return "\n".join(lines)


def iter_weather_lookup(user_message: str) -> Iterator[dict[str, Any]]:
    location = weather_location(user_message)
    if not location:
        text = finish_answer(_NO_PLACE)
        yield {"type": "answer", "text": text}
        yield {"type": "done"}
        return

    yield {"type": "thought", "text": f"Looking up live weather for {location}."}
    reading = fetch_weather(location)

    url = weather_page_url(location)
    yield {"type": "tool_call", "name": "open_page", "args": {"url": url}}
    opened = dispatch("open_page", {"url": url}, approved=True)
    yield {"type": "tool_result", "name": "open_page", "result": (opened or "")[:800]}
    frame = browser_frame_event("open_page")
    if frame:
        yield frame

    if reading is None:
        yield {"type": "tool_call", "name": "read_page", "args": {}}
        page_text = dispatch("read_page", {}, approved=True)
        yield {"type": "tool_result", "name": "read_page", "result": (page_text or "")[:800]}
        frame = browser_frame_event("read_page")
        if frame:
            yield frame
        reading = reading_from_page(page_text, location)

    text = finish_answer(format_weather_reply(reading or {}))
    yield {"type": "answer", "text": text}
    yield {"type": "done"}
