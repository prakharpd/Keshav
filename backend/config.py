"""
Settings. Override any of them in the project's .env file, for example:
    OLLAMA_MODEL=qwen3:1.7b
    OLLAMA_HOST=http://localhost:11434
    AGENT_WORKSPACE=D:/some/folder
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]

MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:1.7b")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")

# The folder the file and shell tools may use.
WORKSPACE = Path(os.environ.get("AGENT_WORKSPACE") or ROOT).resolve()
SUPPORT_DIR = Path(os.environ.get("AGENT_SUPPORT") or ROOT / "support").resolve()
SCREENSHOT_DIR = SUPPORT_DIR / "screenshots"
DOWNLOADS_DIR = SUPPORT_DIR / "downloads"

# Headless, so the browser lives inside the chat page. BROWSER_HEADLESS=0 shows a window.
BROWSER_HEADLESS = os.environ.get("BROWSER_HEADLESS", "1").lower() not in ("0", "false")
