"""
Chat routes: send a message, stream the agent's work, approve a tool, reset.
"""

import json
import threading

from flask import Blueprint, Response, jsonify, request, stream_with_context

from backend.agent.agent_loop import ask_assistant, ask_assistant_events, resume_assistant_events
from backend.browser import browser_close
from backend.flask_app.routes_voice import clear_voice_cache
from backend.memory.conversation_memory import clear as clear_history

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


def clean_mode(data):
    return (data.get("mode") or "").strip().lower()  # "research" forces deep research


@chat.route("/chat/stream", methods=["POST"])
def chat_stream():
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid request — expected JSON"}), 400
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Empty message"}), 400
    return stream_events(lambda: ask_assistant_events(message, clean_mode(data)))


@chat.route("/chat/resume", methods=["POST"])
def chat_resume():
    """Carries on after the person approves or rejects a risky tool."""
    approved = bool((request.get_json(silent=True) or {}).get("approved"))
    return stream_events(lambda: resume_assistant_events(approved))


@chat.route("/chat", methods=["POST"])
def chat_once():
    """Same as /chat/stream, but waits and sends one reply."""
    data = request.get_json(silent=True)
    message = ((data or {}).get("message") or "").strip()
    if not message:
        return jsonify({"error": "Empty message"}), 400
    if not turn_lock.acquire(blocking=False):
        return jsonify({"error": BUSY}), 429
    try:
        return jsonify({"reply": ask_assistant(message, clean_mode(data))})
    except Exception as error:
        return jsonify({"error": str(error)}), 500
    finally:
        turn_lock.release()


@chat.route("/reset", methods=["POST"])
def reset():
    """Forgets the conversation and closes the browser."""
    clear_history()
    try:
        browser_close()
    except Exception as error:
        print(f"[browser] close on reset failed: {error}", flush=True)
    clear_voice_cache()
    return jsonify({"status": "ok"})
