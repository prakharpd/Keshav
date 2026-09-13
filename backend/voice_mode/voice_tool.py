"""
Kokoro text-to-speech — a completely separate feature.

Design rule for this file: nothing else in the app depends on it.
backend/flask_app/app.py imports it inside a try/except, so if Kokoro
is not installed (or the model files are missing) the chat, browser
and research features keep working exactly as before.

Kokoro is loaded lazily — the first /speak request pays the ~2 second
load cost, and every request after that reuses the same model.
"""

import os
import wave
import hashlib
import threading

from backend.voice_mode.voice_config import (
    MODEL_DIR,
    VOICES_FILE,
    CACHE_DIR,
    DEFAULT_VOICE,
    DEFAULT_SPEED,
    SAMPLE_RATE,
    VOICES,
    find_model,
)
from backend.voice_mode.text_cleaning import clean_for_speech, split_sentences

# --- lazy loading -----------------------------------------------------
# _kokoro stays None until someone actually asks for audio. _load_error
# remembers why loading failed so we can show a useful message in the UI
# instead of failing silently.

_kokoro = None
_load_error = None
_lock = threading.Lock()  # only one synthesis at a time


def _load():
    """Load Kokoro once. Returns the model, or None if unavailable."""
    global _kokoro, _load_error

    if _kokoro is not None:
        return _kokoro
    if _load_error is not None:
        return None  # already tried and failed - don't retry every request

    try:
        from kokoro_onnx import Kokoro
    except Exception as e:
        _load_error = f"kokoro-onnx is not installed ({e}). Run: pip install kokoro-onnx"
        return None

    model_file = find_model()
    if model_file is None:
        _load_error = f"No Kokoro model found in {MODEL_DIR}. See README.md."
        return None
    if not os.path.exists(VOICES_FILE):
        _load_error = f"Missing voices file: {VOICES_FILE}. See README.md."
        return None

    try:
        print(f"[voice] loading {os.path.basename(model_file)}, takes a few seconds...", flush=True)
        _kokoro = Kokoro(model_file, VOICES_FILE)
        print("[voice] Kokoro ready.", flush=True)
        return _kokoro
    except Exception as e:
        _load_error = f"Could not load Kokoro: {type(e).__name__}: {e}"
        print("[voice] " + _load_error, flush=True)
        return None


def voice_status():
    """
    What the frontend calls on page load to decide whether to show the
    speaker button at all. Deliberately does NOT load the model - that
    would add seconds to the first page load.
    """
    try:
        import kokoro_onnx  # noqa: F401
        installed = True
    except Exception:
        installed = False

    model_file = find_model()
    models_present = model_file is not None and os.path.exists(VOICES_FILE)

    if not installed:
        reason = "kokoro-onnx not installed"
    elif not models_present:
        reason = "model files not downloaded (see README.md)"
    elif _load_error:
        reason = _load_error
    else:
        reason = "ready"

    return {
        "available": installed and models_present and _load_error is None,
        "reason": reason,
        "voices": VOICES,
        "default_voice": DEFAULT_VOICE,
    }


# --- the actual work --------------------------------------------------

def speak_to_file(text, voice=DEFAULT_VOICE, speed=DEFAULT_SPEED):
    """
    Turn text into a .wav file and return its path.

    Raises RuntimeError with a plain-English message if voice isn't
    available, so the route can show it to the user.
    """
    import numpy as np

    spoken = clean_for_speech(text)
    if not spoken:
        raise RuntimeError("Nothing to say - the message was only images or links.")

    if voice not in VOICES:
        voice = DEFAULT_VOICE

    os.makedirs(CACHE_DIR, exist_ok=True)

    # Same text + same voice + same speed = same audio, so reuse it.
    # This makes the replay button instant.
    key = hashlib.md5(f"{spoken}|{voice}|{speed}".encode("utf-8")).hexdigest()
    out_path = os.path.join(CACHE_DIR, f"{key}.wav")
    if os.path.exists(out_path):
        return out_path

    with _lock:  # one at a time - the server is single-threaded anyway
        kokoro = _load()
        if kokoro is None:
            raise RuntimeError(_load_error or "Voice is not available.")

        pieces = []
        for chunk in split_sentences(spoken):
            samples, _ = kokoro.create(chunk, voice=voice, speed=speed, lang="en-us")
            pieces.append(samples)

        audio = np.concatenate(pieces) if len(pieces) > 1 else pieces[0]

        # float -1..1 -> 16-bit PCM, which every browser can play
        audio = np.clip(audio, -1.0, 1.0)
        pcm = (audio * 32767).astype("<i2")

        with wave.open(out_path, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(SAMPLE_RATE)
            wav.writeframes(pcm.tobytes())

    return out_path


def clear_cache():
    """Delete cached audio. Called by /reset so the folder doesn't grow forever."""
    if not os.path.isdir(CACHE_DIR):
        return 0
    removed = 0
    for name in os.listdir(CACHE_DIR):
        if name.endswith(".wav"):
            try:
                os.remove(os.path.join(CACHE_DIR, name))
                removed += 1
            except Exception:
                pass
    return removed
