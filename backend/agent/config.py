"""
Local inference settings for the Qwen3:1.7b / OpenClaw desktop agent.

Override any of this in the project's .env file instead of editing
code, e.g.:
    OLLAMA_MODEL=qwen3:1.7b
    OLLAMA_HOST=http://localhost:11434
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

_PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:1.7b")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
API_URL = f"{OLLAMA_HOST}/api/chat"

# 1.7B models lose the plot in a 32k window. Keep context tight.
NUM_CTX = int(os.environ.get("OLLAMA_NUM_CTX", "8192"))
TEMPERATURE = float(os.environ.get("OLLAMA_TEMPERATURE", "0.1"))
NUM_PREDICT = int(os.environ.get("OLLAMA_NUM_PREDICT", "512"))

MAX_TOOL_STEPS = int(os.environ.get("MAX_TOOL_STEPS", "12"))
TOOL_RESULT_LIMIT = 4000

# Computer-use workspace: tools may read/write here, not the rest of the disk.
WORKSPACE = Path(os.environ.get("AGENT_WORKSPACE", _PROJECT_ROOT)).resolve()
SOUL_PATH = WORKSPACE / "support" / "workspace" / "SOUL.md"
SCREENSHOT_DIR = WORKSPACE / "support" / "screenshots"
DOWNLOADS_DIR = WORKSPACE / "support" / "downloads"

# Headless by default so Chromium lives inside the chat UI, not a separate window.
# Set BROWSER_HEADLESS=0 to get the old OS window back.
BROWSER_HEADLESS = os.environ.get("BROWSER_HEADLESS", "1").lower() not in ("0", "false")
LIVE_FRAME_PATH = SCREENSHOT_DIR / "live.jpg"
