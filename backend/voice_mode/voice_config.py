"""
Voice settings and where Kokoro's model files live.

Model files are NOT installed by pip. Download them once into
support/voice_models/ — see README.md's Voice section for the links.
"""

from pathlib import Path
import os

# This file lives at backend/voice_mode/voice_config.py, so going up
# two folders lands on the project root regardless of the current
# working directory the app happens to be launched from.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = str(_PROJECT_ROOT / "support" / "voice_models")
CACHE_DIR = str(_PROJECT_ROOT / "support" / "voice_cache")
VOICES_FILE = os.path.join(MODEL_DIR, "voices-v1.0.bin")

# Kokoro ships three sizes of the same model. Whichever one you download
# into support/voice_models/ is the one that gets used - smallest first,
# since the lighter ones are faster on a CPU. Drop in a different file
# later and it switches automatically, no code change needed.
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
# note in backend/flask_app/app.py), so we speak the beginning and stop.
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
