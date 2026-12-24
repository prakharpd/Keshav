"""
Model routes: is the model reachable, which models exist, switch to another one.
"""

import requests
from flask import Blueprint, jsonify, request

from backend.agent import config, provider_state
from backend.flask_app.ollama_models import pulled_model_names
from backend.llm.providers import PROVIDERS

models = Blueprint("models", __name__)


@models.route("/status")
def status():
    """Is the chosen model reachable? Asked once when the page loads."""
    provider = provider_state.ACTIVE_PROVIDER
    model = provider_state.get_active_model()
    if provider != "ollama":
        return jsonify({"connected": True, "provider": provider, "host": provider,
                        "model": model, "model_available": bool(model)})
    answer = {"provider": provider, "host": config.OLLAMA_HOST, "model": model}
    try:
        reply = requests.get(f"{config.OLLAMA_HOST}/api/tags", timeout=5)
        reply.raise_for_status()
        installed = [item["name"] for item in reply.json().get("models", [])]
        return jsonify({**answer, "connected": True, "model_available": model in installed})
    except Exception as error:
        return jsonify({**answer, "connected": False, "model_available": False, "error": str(error)})


@models.route("/models")
def model_list():
    """Feeds the model picker: Ollama models, cloud providers, and what is active."""
    try:
        names = pulled_model_names()
    except Exception:
        names = []
    return jsonify({
        "ollama_models": names,
        "cloud_providers": provider_state.CLOUD_PROVIDERS,
        "active_provider": provider_state.ACTIVE_PROVIDER,
        "active_model": provider_state.get_active_model(),
    })


def check_choice(provider, model, api_key):
    """An error message if this provider and model cannot be used, otherwise None."""
    if provider == "ollama":
        try:
            installed = pulled_model_names()
        except Exception as error:
            return f"Could not verify model with Ollama: {error}"
        if (model or config.MODEL) not in installed:
            return f'Model "{model or config.MODEL}" is not pulled in Ollama'
        return None
    spec = PROVIDERS.get(provider, {})
    if spec.get("needs_key") and not api_key and provider not in provider_state.API_KEYS:
        return f"An API key is required to use {provider}"
    if not (model or spec.get("default_model")):
        return f"Type a model name for {provider}"
    return None


@models.route("/provider", methods=["POST"])
def switch_provider():
    """Switches the model. A pasted API key stays in memory only: never saved, never sent back."""
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid request — expected JSON"}), 400
    provider = (data.get("provider") or "").strip().lower()
    if provider not in provider_state.KNOWN_PROVIDERS:
        return jsonify({"error": f'Unknown provider "{provider}"'}), 400
    model = (data.get("model") or "").strip() or None
    api_key = (data.get("api_key") or "").strip() or None
    if provider == "ollama":
        model = model or config.MODEL
    problem = check_choice(provider, model, api_key)
    if problem:
        return jsonify({"error": problem}), 400
    provider_state.set_provider(provider, model=model, api_key=api_key)
    return jsonify({"status": "ok", "provider": provider, "model": provider_state.get_active_model()})
