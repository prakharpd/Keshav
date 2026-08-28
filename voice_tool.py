"""
Kokoro text-to-speech — a completely separate feature.

Design rule for this file: nothing else in the app depends on it.
app.py imports it inside a try/except, so if Kokoro is not installed
(or the model files are missing) the chat, browser and research
features keep working exactly as they did before.

Kokoro is loaded lazily — the first /speak request pays the ~2 second
load cost, and every request after that reuses the same model.

Model files are NOT installed by pip. Download them once into
./voice_models/ :
  kokoro-v1.0.onnx   (~310 MB)
  voices-v1.0.bin    (~27 MB)
See README_VOICE.md for the exact links.
"""

import os
import re
import wave
import hashlib
import threading

MODEL_DIR = "./voice_models"
VOICES_FILE = os.path.join(MODEL_DIR, "voices-v1.0.bin")
CACHE_DIR = "./voice_cache"

# Kokoro ships three sizes of the same model. Whichever one you download
# into voice_models/ is the one that gets used - smallest first, since
# the lighter ones are faster on a CPU. Drop in a different file later
# and it switches automatically, no code change needed.
MODEL_CHOICES = [
    "kokoro-v1.0.int8.onnx",   # ~88 MB  - fastest, slightly rougher
    "kokoro-v1.0.fp16.onnx",   # ~169 MB - good middle ground
    "kokoro-v1.0.onnx",        # ~310 MB - best quality, heaviest
]


def find_model():
    """Return the path of the first model file that actually exists."""
    for name in MODEL_CHOICES:
        path = os.path.join(MODEL_DIR, name)
        if os.path.exists(path):
            return path
    return None

DEFAULT_VOICE = "af_heart"
DEFAULT_SPEED = 1.0
SAMPLE_RATE = 24000  # Kokoro always outputs 24 kHz

# A research report can be 5000+ characters. Reading all of it out loud
# would take several minutes and freeze the server (see the threading
# note in app.py), so we speak the beginning and stop.
MAX_CHARS = 1500

# Voices worth offering. Kokoro ships many more - these are the clearest.
VOICES = [
    "af_heart",    # American female, warm - good default
    "af_bella",    # American female, brighter
    "am_michael",  # American male
    "bf_emma",     # British female
    "bm_george",   # British male
    "hf_alpha",    # Hindi female
    "hm_omega",    # Hindi male
]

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
        _load_error = f"No Kokoro model found in {MODEL_DIR}. See README_VOICE.md."
        return None
    if not os.path.exists(VOICES_FILE):
        _load_error = f"Missing voices file: {VOICES_FILE}. See README_VOICE.md."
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
        reason = "model files not downloaded (see README_VOICE.md)"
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


# --- turning a chat reply into something worth reading aloud ----------

def clean_for_speech(text):
    """
    Strip markdown so Kokoro doesn't literally say
    "exclamation bracket description bracket slash downloads slash
    image underscore 28 dot webp".

    The chat bubbles keep their formatting - this only affects audio.
    """
    if not text:
        return ""

    # images: drop them completely, they're shown in the side panel
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)

    # links: keep the words, drop the URL
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)

    # code blocks and inline code
    text = re.sub(r"```[\s\S]*?```", " (code block) ", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)

    # bold / italic / headings / list bullets / blockquotes
    text = re.sub(r"\*\*([^*]*)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]*)\*", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*>\s?", "", text, flags=re.MULTILINE)

    # bare URLs - nobody wants to hear "h t t p s colon slash slash"
    text = re.sub(r"https?://\S+", " ", text)

    # emoji and other symbols Kokoro can't pronounce
    text = re.sub(r"[\U00010000-\U0010ffff]", " ", text)
    text = re.sub(r"[←-⯿☀-➿]", " ", text)

    # tidy up whitespace
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    text = text.strip()

    if len(text) > MAX_CHARS:
        # cut at the last sentence end so it doesn't stop mid-word
        cut = text[:MAX_CHARS]
        last_stop = max(cut.rfind("."), cut.rfind("!"), cut.rfind("?"))
        if last_stop > MAX_CHARS // 2:
            cut = cut[: last_stop + 1]
        text = cut + " That's the short version."

    return text


def _split_sentences(text):
    """
    Kokoro handles a few sentences at a time best. Splitting also lets
    long replies start playing sooner in a future streaming version.
    """
    parts = re.split(r"(?<=[.!?])\s+", text)
    chunks = []
    current = ""
    for part in parts:
        if len(current) + len(part) < 400:
            current = (current + " " + part).strip()
        else:
            if current:
                chunks.append(current)
            current = part
    if current:
        chunks.append(current)
    return chunks or [text]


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
        for chunk in _split_sentences(spoken):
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
