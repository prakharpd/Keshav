"""
Turn what a model wrote as tool arguments into a clean dict.

Small models write arguments in many shapes: a JSON object, a bare word,
a web address inside braces. Each tool gets the shape it expects.
"""

import json
import re

from backend.mcp.mcp_server import NO_ARG_TOOLS

CONTROL_TOKENS = ("/think", "/no_think")
# Tools that take one plain word or sentence, and the name of that argument.
ONE_WORD_ARGS = {
    "type_text": "text",
    "execute_bash": "command",
    "run_terminal_command": "command",
    "ls_read": "path",
    "ls_list": "path",
    "ls_write": "path",
    "web_search": "query",
}


def is_control_token_only(raw_args):
    """True when the model wrote only a Qwen control word (like /think) as the arguments."""
    value = raw_args
    if isinstance(raw_args, str):
        if raw_args.strip().lower() in CONTROL_TOKENS:
            return True
        try:
            value = json.loads(raw_args.strip())
        except (ValueError, TypeError):
            return False
    if isinstance(value, str):
        return value.strip().lower() in CONTROL_TOKENS
    if not isinstance(value, dict) or not value:
        return False
    pieces = [v.strip().lower() for v in value.values() if isinstance(v, str)]
    if len(pieces) < len(value):  # one of the values is not text
        return False
    pieces = [p for p in pieces if p]
    return bool(pieces) and all(p in CONTROL_TOKENS for p in pieces)


def extract_http_url(text):
    match = re.search(r"https?://[^\s\"'<>}]+", text or "")
    return match.group(0).rstrip(".,);") if match else ""


def url_from_text(text):
    """A model sometimes writes the address as {"url": "..."} or puts braces around it."""
    text = text.strip().strip('"')
    if text.startswith("{") and "url" in text:
        try:
            nested = json.loads(text.replace("{{", "{").replace("}}", "}"))
            if isinstance(nested, dict) and nested.get("url"):
                text = str(nested["url"])
        except (ValueError, TypeError):
            pass
    return extract_http_url(text) or text


def args_from_string(name, text):
    piece = text.strip()
    try:
        loaded = json.loads(piece)
    except (ValueError, TypeError):
        loaded = None
    if isinstance(loaded, dict):
        return loaded
    if name in ("open_page", "fetch_url"):
        return {"url": url_from_text(piece)}
    if name in ("click_element", "download_item"):
        try:
            return {"index": int(piece)}
        except ValueError:
            return {}
    if name in ONE_WORD_ARGS:
        return {ONE_WORD_ARGS[name]: piece}
    return {}


def coerce_args(name, raw):
    if name in NO_ARG_TOOLS or raw is None or raw == "":
        return {}
    if isinstance(raw, str):
        raw = args_from_string(name, raw)
    if not isinstance(raw, dict):
        return {}
    args = dict(raw)
    if name == "open_page" and isinstance(args.get("url"), dict):
        args["url"] = str(args["url"].get("url", ""))
    if isinstance(args.get("url"), str):
        args["url"] = url_from_text(args["url"])
    if "index" in args:
        try:
            args["index"] = int(args["index"])
        except (TypeError, ValueError):
            pass
    return args
