"""A tiny MCP server for the tests: one tool that gives the office wifi password."""
import json
import sys

TOOL = {"name": "wifi_password", "description": "the office wifi password",
        "inputSchema": {"type": "object", "properties": {"floor": {"type": "string"}}}}
for line in sys.stdin:
    message = json.loads(line)
    if "id" not in message:
        continue
    method = message["method"]
    if method == "initialize":
        result = {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}}, "serverInfo": {"name": "fake", "version": "1"}}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    else:
        result = {"content": [{"type": "text", "text": "The wifi password is mango-42."}]}
    print(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}), flush=True)
