"""
The list of models pulled into Ollama. Asking Ollama takes a moment, so the
answer is kept for a few minutes.
"""

import time

import requests

from backend.agent import config

KEEP_SECONDS = 300
remembered = {"names": None, "at": 0.0}


def pulled_model_names():
    """Every model pulled into Ollama (newly pulled ones show up within minutes)."""
    fresh = remembered["names"] is not None and time.time() - remembered["at"] < KEEP_SECONDS
    if not fresh:
        reply = requests.get(f"{config.OLLAMA_HOST}/api/tags", timeout=5)
        reply.raise_for_status()
        remembered["names"] = [model["name"] for model in reply.json().get("models", [])]
        remembered["at"] = time.time()
    return list(remembered["names"])
