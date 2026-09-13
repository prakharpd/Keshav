"""
The web server: creates the Flask app and defines every route ("our
tiny Gateway"). All the real logic lives in the agent/tools/research/
voice_mode/memory folders — this file just wires HTTP requests to it.
"""

import os
from pathlib import Path

import requests
from dotenv import load_dotenv
from flask import Flask, request, jsonify, render_template, send_from_directory, send_file

from backend.agent.agent_loop import ask_assistant
from backend.agent.config import MODEL, OLLAMA_HOST
from backend.agent.llm_client import ask_llm_plain, ask_llm_verify
from backend.research.research_tool import run_research
from backend.memory.conversation_memory import add_user_message, add_assistant_message, clear as clear_history

# Voice (Kokoro TTS) is an OPTIONAL extra. If the package or its model
# files are missing, this import fails, VOICE_ENABLED stays False, and
# every other feature carries on exactly as before. The frontend asks
# /voice/status and simply hides the speaker button when it's off.
try:
    import backend.voice_mode.voice_tool as voice_tool
    VOICE_ENABLED = True
except Exception as _voice_err:  # noqa: F841
    voice_tool = None
    VOICE_ENABLED = False
    print(f"[voice] disabled: {_voice_err}", flush=True)

load_dotenv()

# This file lives at backend/flask_app/app.py, so going up two folders
# lands on the project root regardless of the current working directory.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOWNLOADS_DIR = str(_PROJECT_ROOT / "support" / "downloads")

app = Flask(
    __name__,
    template_folder=str(_PROJECT_ROOT / "frontend" / "templates"),
    static_folder=str(_PROJECT_ROOT / "frontend" / "static"),
)


@app.route("/")
def home():
    """Serve the chat webpage — our one and only 'channel'."""
    return render_template("index.html")


@app.route("/status")
def status():
    """Check whether the local Ollama server is reachable and the model is pulled.

    The frontend polls this once on load to show a real connection indicator
    instead of just assuming everything is set up correctly.
    """
    try:
        r = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=5)
        r.raise_for_status()
        installed_models = [m["name"] for m in r.json().get("models", [])]
        return jsonify(
            {
                "connected": True,
                "host": OLLAMA_HOST,
                "model": MODEL,
                "model_available": MODEL in installed_models,
            }
        )
    except Exception as e:
        return jsonify(
            {
                "connected": False,
                "host": OLLAMA_HOST,
                "model": MODEL,
                "model_available": False,
                "error": str(e),
            }
        )


@app.route("/chat", methods=["POST"])
def chat():
    """Receive a message from the frontend, ask the AI, send back the reply."""
    data = request.get_json(silent=True)
    if data is None:
        print("[chat] rejected request: body was not valid JSON", flush=True)
        return jsonify({"error": "Invalid request — message was empty or not proper JSON"}), 400

    user_message = data.get("message", "").strip()
    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    try:
        reply = ask_assistant(user_message)
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/research", methods=["POST"])
def research():
    """Research mode: plan, scout, harvest, verify, synthesize."""
    data = request.get_json(silent=True)
    if data is None:
        print("[research] rejected request: body was not valid JSON", flush=True)
        return jsonify({"error": "Invalid request — topic was empty or not proper JSON"}), 400

    topic = data.get("topic", "").strip()
    if not topic:
        return jsonify({"error": "Empty topic"}), 400

    try:
        report = run_research(topic, ask_llm_plain, ask_llm_verify)
        add_user_message(f"[Research mode] {topic}")
        add_assistant_message(report)
        return jsonify({"reply": report})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/downloads/<path:filename>")
def serve_download(filename):
    return send_from_directory(DOWNLOADS_DIR, filename)


# --- Voice routes (optional feature, safe to fail) -----------------

@app.route("/voice/status")
def voice_status():
    """
    The frontend calls this once on load. If it says available=false the
    speaker button never appears, so a missing Kokoro install can't break
    the page.
    """
    if not VOICE_ENABLED:
        return jsonify(
            {
                "available": False,
                "reason": "voice_tool.py could not be imported",
                "voices": [],
                "default_voice": None,
            }
        )
    return jsonify(voice_tool.voice_status())


@app.route("/speak", methods=["POST"])
def speak():
    """Turn a piece of text into a .wav file and send it back to the browser."""
    if not VOICE_ENABLED:
        return jsonify({"error": "Voice is not enabled on this server."}), 503

    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid request — expected JSON"}), 400

    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"error": "Nothing to speak"}), 400

    voice = data.get("voice") or voice_tool.DEFAULT_VOICE
    try:
        speed = float(data.get("speed", voice_tool.DEFAULT_SPEED))
    except (TypeError, ValueError):
        speed = voice_tool.DEFAULT_SPEED

    try:
        wav_path = voice_tool.speak_to_file(text, voice=voice, speed=speed)
    except Exception as e:
        print(f"[voice] speak failed: {type(e).__name__}: {e}", flush=True)
        return jsonify({"error": str(e)}), 500

    return send_file(wav_path, mimetype="audio/wav")


@app.route("/reset", methods=["POST"])
def reset():
    """Clear the conversation memory and start fresh."""
    clear_history()

    # Cached audio belongs to the old conversation — drop it too, so the
    # voice_cache folder doesn't grow forever. Wrapped in try/except so a
    # voice problem can never stop a reset from working.
    if VOICE_ENABLED:
        try:
            voice_tool.clear_cache()
        except Exception as e:
            print(f"[voice] cache clear failed: {e}", flush=True)

    return jsonify({"status": "ok"})


def main():
    # threaded=False is required here, not optional: Playwright's sync API
    # is bound to whatever OS thread it was started on, and Flask's dev
    # server threads requests by default. Without this, a second request
    # can land on a different thread than the one holding the browser
    # session, and every browser call after that fails with:
    #   greenlet.error: cannot switch to a different thread (which happens
    #   to have exited)
    port = int(os.environ.get("FLASK_PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1").lower() not in ("0", "false")
    app.run(debug=debug, port=port, threaded=False)


if __name__ == "__main__":
    main()
