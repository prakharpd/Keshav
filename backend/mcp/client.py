"""
A small MCP client over stdio: newline separated JSON-RPC to a program we
start ourselves.
"""

import json
import os
import queue
import shutil
import subprocess
import threading

PROTOCOL = "2025-11-25"
START_SECONDS = 60  # "npx" may need to fetch the server first
CALL_SECONDS = 60


class Server:
    def __init__(self, name, command, args=(), env=None):
        self.name, self.number = name, 0
        self.inbox = queue.Queue()
        self.process = subprocess.Popen(
            [shutil.which(command) or command, *args], env={**os.environ, **(env or {})},
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace")
        threading.Thread(target=self.listen, daemon=True).start()
        hello = {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "keshav", "version": "3.0"}}
        self.request("initialize", hello, START_SECONDS)
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def listen(self):
        for line in self.process.stdout:
            try:
                self.inbox.put(json.loads(line))
            except ValueError:
                continue  # a log line, not a message

    def send(self, message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def request(self, method, params, timeout=CALL_SECONDS):
        self.number += 1
        number = self.number
        self.send({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
        while True:
            try:
                message = self.inbox.get(timeout=timeout)
            except queue.Empty:
                raise TimeoutError(f"The MCP server {self.name} did not answer.") from None
            if message.get("id") != number:
                continue
            if "error" in message:
                raise RuntimeError(f"{self.name}: {message['error'].get('message')}")
            return message.get("result") or {}

    def tools(self):
        return self.request("tools/list", {}).get("tools", [])

    def call(self, tool, arguments):
        """(text, True if it worked)."""
        result = self.request("tools/call", {"name": tool, "arguments": arguments})
        parts = [part.get("text", "") for part in result.get("content") or [] if part.get("type") == "text"]
        return "\n".join(parts), not result.get("isError")

    def close(self):
        self.process.kill()
        self.process.wait()
        self.process.stdin.close()
