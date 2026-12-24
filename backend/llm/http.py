"""
Sending a request to a model server and reading what comes back.

Servers differ in which fields they accept. When one refuses an optional
field we drop it and try again, so one adapter works with many servers.
"""

import json
import time

import requests

CONNECT_SECONDS = 10
READ_SECONDS = 300  # a small model on a laptop can be slow
BUSY_CODES = (429, 500, 502, 503, 529)
BUSY_WAITS = (2, 6)
OPTIONAL = ("response_format", "reasoning_effort", "temperature", "think", "format",
            "fallbacks", "output_config", "responseJsonSchema")


class LLMError(RuntimeError):
    """Anything that goes wrong while talking to a model. The message is for the person."""


def error_text(response):
    try:
        data = response.json()
    except ValueError:
        return (response.text or response.reason or "")[:300]
    error = data.get("error", data) if isinstance(data, dict) else data
    if isinstance(error, dict):
        error = error.get("message") or error
    return str(error)[:300]


def drop_refused(body, message):
    """Takes out the field the server complained about. True if the body changed."""
    if "max_completion_tokens" in message and "max_tokens" in body:
        body["max_completion_tokens"] = body.pop("max_tokens")
        return True
    for place in (body, body.get("generationConfig") or {}):
        for field in OPTIONAL:
            if field in place and field.lower() in message:
                place.pop(field)
                return True
    return False


def fail(name, response):
    detail = error_text(response)
    code = response.status_code
    if code in (401, 403) or "api key" in detail.lower():
        raise LLMError(f"{name}: the API key was rejected. ({detail})")
    if code == 404:
        raise LLMError(f"{name}: model or address not found. ({detail})")
    if code == 429:
        raise LLMError(f"{name}: rate limit or quota reached. ({detail})")
    raise LLMError(f"{name} error {code}: {detail}")


def send(name, url, headers, body, stream=False):
    """POSTs the body. Returns a good response or raises LLMError."""
    waits = list(BUSY_WAITS)
    for _attempt in range(7):
        try:
            response = requests.post(url, headers=headers, json=body, stream=stream,
                                     timeout=(CONNECT_SECONDS, READ_SECONDS))
        except requests.ConnectionError as problem:
            raise LLMError(f"Cannot reach {name} at {url}. Is it running?") from problem
        except requests.Timeout as problem:
            raise LLMError(f"{name} took too long to answer.") from problem
        if response.ok:
            return response
        if response.status_code == 400 and drop_refused(body, error_text(response).lower()):
            continue
        if response.status_code in BUSY_CODES and waits:
            time.sleep(waits.pop(0))
            continue
        break
    fail(name, response)


def events(response):
    """The JSON objects of a streamed reply: "data:" lines, or one object per line."""
    response.encoding = "utf-8"
    for line in response.iter_lines(decode_unicode=True):
        line = (line or "").strip()
        if line.startswith("data:"):
            line = line[5:].strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("error"):
            raise LLMError(f"The model stopped with an error: {event['error']}")
        yield event
