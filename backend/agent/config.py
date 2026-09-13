"""
Which Ollama model/server the agent talks to, and its safety limits.

Override any of this in the project's .env file instead of editing
code, e.g.:
    OLLAMA_MODEL=gemma4:31b-cloud
    OLLAMA_HOST=http://localhost:11434
"""

import os
from dotenv import load_dotenv

load_dotenv()  # reads the .env file at the project root, if present

MODEL = os.environ.get("OLLAMA_MODEL", "gemma4:31b-cloud")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
API_URL = f"{OLLAMA_HOST}/api/chat"

MAX_TOOL_STEPS = 14  # safety limit so a confused model can't loop forever
