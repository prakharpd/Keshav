"""
Model routes: is the model reachable, which models exist, switch to another one.
"""

import requests
from flask import Blueprint, jsonify, request

from backend import config
from backend.flask_app.ollama_models import is_pulled, pulled_model_names
from backend.llm import state
from backend.llm.providers import CLOUD_PROVIDERS, PROVIDERS

models = Blueprint("models", __name__)


@models.route("/status")
def status():
    """Is the chosen model reachable? Asked once when the page loads."""
    provider, model = state.current["provider"], state.model_name()
    if provider != "ollama":
        return jsonify({"connected": True, "provider": provider, "host": provider,
                        "model": model, "model_available": bool(model)})
    answer = {"provider": provider, "host": config.OLLAMA_HOST, "model": model}
    try:
        reply = requests.get(f"{config.OLLAMA_HOST}/api/tags", timeout=5)
        reply.raise_for_status()
        installed = [item["name"] for item in reply.json().get("models", [])]
        return jsonify({**answer, "connected": True, "model_available": is_pulled(model, installed)})
    except Exception as error:
        return jsonify({**answer, "connected": False, "model_available": False, "error": str(error)})


@models.route("/models")
def model_list():
    """Feeds the model picker: Ollama models, cloud providers, and what is active."""
    try:
        names = pulled_model_names()
    except Exception:
        names = []
    return jsonify({"ollama_models": names, "cloud_providers": CLOUD_PROVIDERS,
                    "active_provider": state.current["provider"], "active_model": state.model_name()})


def check_choice(provider, model, api_key):
    """An error message if this provider and model cannot be used, otherwise None."""
    if provider == "ollama":
        try:
            installed = pulled_model_names()
        except Exception as error:
            return f"Could not verify model with Ollama: {error}"
        if not is_pulled(model, installed):
            return f'Model "{model}" is not pulled in Ollama'
        return None
    spec = PROVIDERS[provider]
    if spec["needs_key"] and not api_key and provider not in state.api_keys:
        return f"An API key is required to use {provider}"
    if not (model or spec["default_model"]):
        return f"Type a model name for {provider}"
    return None


@models.route("/provider", methods=["POST"])
def switch_provider():
    """Switches the model. A pasted API key stays in memory only: never saved, never sent back."""
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid request — expected JSON"}), 400
    provider = (data.get("provider") or "").strip().lower()
    if provider not in PROVIDERS:
        return jsonify({"error": f'Unknown provider "{provider}"'}), 400
    model = (data.get("model") or "").strip()
    api_key = (data.get("api_key") or "").strip()
    if provider == "ollama":
        model = model or config.MODEL
    problem = check_choice(provider, model, api_key)
    if problem:
        return jsonify({"error": problem}), 400
    state.set_provider(provider, model=model, api_key=api_key)
    return jsonify({"status": "ok", "provider": provider, "model": state.model_name()})
