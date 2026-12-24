"""
Chat routes: send a message, stream the agent's work, approve a step or
continue after a human check, stop, reset.
"""

import json
import threading

from flask import Blueprint, Response, jsonify, request, stream_with_context

from backend.agent import assistant
from backend.browser import browser_close
from backend.flask_app.routes_voice import clear_voice_cache

chat = Blueprint("chat", __name__)
turn_lock = threading.Lock()  # the agent works on one message at a time
BUSY = "I am still working on your last message."


def event_line(event):
    return f"data: {json.dumps(event, default=str)}\n\n"


def stream_events(make_events):
    """Sends the agent's events to the page as they happen."""

    def generate():
        if not turn_lock.acquire(blocking=False):
            yield event_line({"type": "error", "text": BUSY})
            return
        try:
            for event in make_events():
                yield event_line(event)
        finally:
            turn_lock.release()

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return Response(stream_with_context(generate()), mimetype="text/event-stream", headers=headers)


@chat.route("/chat/stream", methods=["POST"])
def chat_stream():
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid request — expected JSON"}), 400
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Empty message"}), 400
    mode = (data.get("mode") or "").strip().lower()  # "research" forces deep research
    return stream_events(lambda: assistant.handle(message, mode))


@chat.route("/chat/resume", methods=["POST"])
def chat_resume():
    """Carries on after the person approves a step, or has done a human check."""
    approved = bool((request.get_json(silent=True) or {}).get("approved"))
    return stream_events(lambda: assistant.resume(approved))


@chat.route("/chat/stop", methods=["POST"])
def chat_stop():
    assistant.stop()
    return jsonify({"status": "ok"})


@chat.route("/reset", methods=["POST"])
def reset():
    """Forgets the conversation and closes the browser."""
    assistant.stop()
    assistant.reset()
    try:
        browser_close()
    except Exception as error:
        print(f"[browser] close on reset failed: {error}", flush=True)
    clear_voice_cache()
    return jsonify({"status": "ok"})
