"""
Turns the servers in support/mcp.json into tools. Example of that file:

    {"servers": {"notes": {"command": "npx", "args": ["-y", "some-mcp-server"]}}}

Their tools ask for your OK before running, unless the server has "approve": false.
"""

import json

from backend import config
from backend.mcp.client import Server
from backend.tools.base import Result, Tool
from backend.web.text import tokens

SETTINGS = config.SUPPORT_DIR / "mcp.json"
MOST_TEXT = 4000
loaded = {"tools": None}


def make_tool(server, spec, ask):
    name = f"{server.name}_{spec['name']}"
    about = " ".join((spec.get("description") or spec["name"]).split())[:160]
    words = set(tokens(f"{name.replace('_', ' ')} {about}"))

    def run(args, turn):
        given = {key: value for key, value in args.items() if value not in ("", None) and key != "input"}
        text, ok = server.call(spec["name"], given)
        number = turn.add_source(name, "")
        return Result(text[:MOST_TEXT], ok=ok, evidence=f"[{number}] result of {name}\n{text[:MOST_TEXT]}")

    def offer(turn):
        return turn.limits.tier == "large" or bool(words & set(tokens(turn.message)))

    schema = spec.get("inputSchema") or {}
    fields = schema.get("properties") or None
    check = (lambda args, turn: f"This uses the outside tool {name}.") if ask else None
    optional = set(fields or {}) - set(schema.get("required") or [])
    return Tool(name, about, run, offer, fields, check, optional=optional)


def load():
    try:
        servers = json.loads(SETTINGS.read_text(encoding="utf-8")).get("servers", {})
    except (OSError, ValueError):
        return []
    found = []
    for name, spec in servers.items():
        try:
            server = Server(name, spec["command"], spec.get("args", []), spec.get("env"))
            found += [make_tool(server, tool, spec.get("approve", True)) for tool in server.tools()]
        except Exception as problem:  # one broken server must not stop the app
            print(f"[mcp] {name} did not start: {problem}", flush=True)
    return found


def outside_tools():
    if loaded["tools"] is None:
        loaded["tools"] = load()
    return loaded["tools"]
