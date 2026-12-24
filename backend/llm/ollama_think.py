"""Which Ollama models can "think"? Only those accept the think flag, so we ask once and remember."""

import requests

THINKING_CACHE = {}


def can_think(base_url, model):
    key = (base_url, model)
    if key not in THINKING_CACHE:
        found = False
        try:
            response = requests.post(f"{base_url}/api/show", json={"model": model}, timeout=10)
            if response.ok:
                found = "thinking" in (response.json().get("capabilities") or [])
        except (requests.RequestException, ValueError):
            found = False
        THINKING_CACHE[key] = found
    return THINKING_CACHE[key]
