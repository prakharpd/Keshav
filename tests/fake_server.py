"""
A small web server that answers like Ollama, OpenAI, Claude and Gemini do, so
the connections can be tested over real HTTP without a key or the internet.

Special model names: "missing" is not found, "busy" is overloaded once,
"plain" refuses schemas. The key "wrong" is rejected.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PIECES = ("Hel", "lo")
CHOICE = '{"tool": "a"}'
KEY_PLACES = ("Authorization", "x-api-key", "x-goog-api-key")


def kind_of(path):
    if path.startswith("/api/"):
        return "ollama"
    if path.startswith("/v1/messages"):
        return "anthropic"
    return "gemini" if ":" in path else "openai"


def whole(kind, text):
    return {"ollama": {"message": {"content": text}, "done": True},
            "openai": {"choices": [{"message": {"content": text}}]},
            "anthropic": {"content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}],
                          "stop_reason": "end_turn"},
            "gemini": {"candidates": [{"content": {"parts": [{"text": "hidden", "thought": True}, {"text": text}]}}]},
            }[kind]


def piece(kind, text):
    if kind == "anthropic":
        return {"type": "content_block_delta", "delta": {"type": "text_delta", "text": text}}
    if kind == "openai":
        return {"choices": [{"delta": {"content": text}}]}
    return whole(kind, text)


def stream_of(kind):
    """The reply in pieces, written the way each server writes it."""
    rows = [json.dumps(piece(kind, text)) for text in PIECES]
    if kind == "ollama":
        return "\n".join(rows) + "\n"
    first = 'event: message_start\ndata: {"type": "message_start"}\n\n' if kind == "anthropic" else ""
    last = "data: [DONE]\n\n" if kind == "openai" else ""
    return first + "".join(f"data: {row}\n\n" for row in rows) + last


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # "what is this model?"
        self.answer(200, {"data": [{"id": "m", "context_length": 32000}], "max_input_tokens": 200000,
                          "inputTokenLimit": 1000000})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        kind, text = kind_of(self.path), json.dumps(body)
        model = body.get("model") or self.path.split("/models/")[-1].split(":")[0]
        self.server.asked.append(body)
        if self.path == "/api/show":
            return self.answer(200, {"details": {"parameter_size": "2.0B"}, "model_info": {"q.context_length": 40960}})
        if any("wrong" in self.headers.get(place, "") for place in KEY_PLACES):
            return self.answer(401, {"error": {"message": "invalid key"}})
        if model == "missing":
            return self.answer(404, {"error": {"message": "no such model"}})
        if model == "busy" and len(self.server.asked) == 1:
            return self.answer(503, {"error": "overloaded"})
        if model == "plain" and "response_format" in body:
            return self.answer(400, {"error": {"message": "unknown field response_format"}})
        if body.get("stream") or "streamGenerate" in self.path:
            return self.answer(200, stream_of(kind))
        return self.answer(200, whole(kind, CHOICE if '"enum"' in text or "JSON object" in text else "".join(PIECES)))

    def answer(self, code, data):
        raw = (data if isinstance(data, str) else json.dumps(data)).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *_args):
        pass  # quiet


def start():
    """(server, address). server.asked holds every body it was sent."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.asked = []
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def stop(server):
    server.shutdown()
    server.server_close()
