"""
Voice routes (text to speech). Voice is an optional extra: if the Kokoro
package or its files are missing, this stays switched off and the rest of
the app carries on without it.
"""

from flask import Blueprint, jsonify, request, send_file

try:
    import backend.voice_mode.voice_tool as voice_tool
    VOICE_ENABLED = True
except Exception as problem:
    voice_tool = None
    VOICE_ENABLED = False
    print(f"[voice] disabled: {problem}", flush=True)

voice = Blueprint("voice", __name__)


def clear_voice_cache():
    """Old audio belongs to the old conversation, so a reset drops it too."""
    if not VOICE_ENABLED:
        return
    try:
        voice_tool.clear_cache()
    except Exception as problem:
        print(f"[voice] cache clear failed: {problem}", flush=True)


@voice.route("/voice/status")
def voice_status():
    """Asked once on page load. If it says not available, the speaker button stays hidden."""
    if not VOICE_ENABLED:
        reason = "voice_tool.py could not be imported"
        return jsonify({"available": False, "reason": reason, "voices": [], "default_voice": None})
    return jsonify(voice_tool.voice_status())


@voice.route("/speak", methods=["POST"])
def speak():
    """Turns text into a .wav file and sends it back."""
    if not VOICE_ENABLED:
        return jsonify({"error": "Voice is not enabled on this server."}), 503
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid request — expected JSON"}), 400
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"error": "Nothing to speak"}), 400
    try:
        speed = float(data.get("speed", voice_tool.DEFAULT_SPEED))
    except (TypeError, ValueError):
        speed = voice_tool.DEFAULT_SPEED
    try:
        path = voice_tool.speak_to_file(text, voice=data.get("voice") or voice_tool.DEFAULT_VOICE, speed=speed)
    except Exception as problem:
        print(f"[voice] speak failed: {type(problem).__name__}: {problem}", flush=True)
        return jsonify({"error": str(problem)}), 500
    return send_file(path, mimetype="audio/wav")
