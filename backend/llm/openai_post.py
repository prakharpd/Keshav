"""Sending a request to an OpenAI-style server, and turning its errors into plain words."""

import requests

from backend.llm.base import LLMError
from backend.llm.wire import error_text

# Fields some servers refuse. If the server says so, we drop the field and try again.
OPTIONAL_FIELDS = ("response_format", "temperature", "max_tokens", "max_completion_tokens", "stop")


def drop_refused_field(body, message):
    """Remove the optional field the server complained about. True if one was removed."""
    for field in OPTIONAL_FIELDS:
        if field in body and field in message:
            if field == "max_tokens" and "max_completion_tokens" in message:
                body["max_completion_tokens"] = body.pop("max_tokens")
            else:
                body.pop(field)
            return True
    return False


def post_chat(url, headers, body, timeout, stream):
    for _attempt in range(4):
        try:
            response = requests.post(url, headers=headers, json=body, timeout=timeout, stream=stream)
        except requests.ConnectionError as exc:
            raise LLMError(f"Cannot reach {url}. ({exc.__class__.__name__})") from exc
        except requests.Timeout as exc:
            raise LLMError("The model took too long to answer.") from exc
        if response.status_code != 400 or not drop_refused_field(body, error_text(response).lower()):
            return response
    return response


def check_reply(response, provider, model):
    detail = error_text(response) if not response.ok else ""
    if response.status_code in (401, 403):
        raise LLMError(f"{provider}: the API key was rejected. ({detail})")
    if response.status_code == 404:
        raise LLMError(f"{provider}: model '{model}' was not found. ({detail})")
    if response.status_code == 429:
        raise LLMError(f"{provider}: rate limit or quota reached. ({detail})")
    if not response.ok:
        raise LLMError(f"{provider} error {response.status_code}: {detail}")
